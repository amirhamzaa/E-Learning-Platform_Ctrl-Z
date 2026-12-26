#!/usr/bin/env python3
"""Automated MariaDB / MySQL Backup Script for Shikhbe Shobai LMS.

Usage:
    python scripts/backup_db.py [--output-dir /var/backups/mysql] [--retention-days 7]

Features:
    - Reads active DB configuration securely from app.core.config.settings.
    - Exports compressed .sql.gz archives with timestamped naming.
    - Cleans up stale backups beyond retention period.
    - Can be scheduled as a daily cron job or Windows Task Scheduler action.
"""

from __future__ import annotations

import argparse
import gzip
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Ensure backend root is on sys.path
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("backup_db")


def perform_backup(output_dir: Path, retention_days: int) -> Path:
    """Exports and compresses database dump, then prunes aged archives."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    db_name = settings.MYSQL_DATABASE
    backup_file = output_dir / f"{db_name}_backup_{timestamp}.sql.gz"

    logger.info("Initiating database backup for '%s'...", db_name)

    # Check for mysqldump binary in PATH
    mysqldump_bin = shutil.which("mysqldump")
    if not mysqldump_bin:
        # Common Windows MySQL default locations fallback
        candidate_paths = [
            Path(r"C:\Program Files\MariaDB 11.4\bin\mysqldump.exe"),
            Path(r"C:\Program Files\MariaDB\bin\mysqldump.exe"),
            Path(r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe"),
            Path(r"C:\xampp\mysql\bin\mysqldump.exe"),
        ]
        for candidate in candidate_paths:
            if candidate.exists():
                mysqldump_bin = str(candidate)
                break

    if not mysqldump_bin:
        raise RuntimeError(
            "mysqldump binary was not found in PATH or standard system directories. "
            "Please ensure MySQL/MariaDB client tools are installed."
        )

    cmd = [
        mysqldump_bin,
        f"-h{settings.MYSQL_HOST}",
        f"-P{settings.MYSQL_PORT}",
        f"-u{settings.MYSQL_USER}",
        "--single-transaction",
        "--quick",
        "--routines",
        "--triggers",
        db_name,
    ]

    # Handle password safely via environment variable if present
    env = os.environ.copy()
    if settings.MYSQL_PASSWORD:
        env["MYSQL_PWD"] = settings.MYSQL_PASSWORD

    logger.info("Executing mysqldump via %s to %s", mysqldump_bin, backup_file)

    with gzip.open(backup_file, "wb") as gz_out:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        stdout, stderr = process.communicate()

        if process.returncode != 0:
            err_msg = stderr.decode("utf-8", errors="replace")
            logger.error("mysqldump failed with code %d: %s", process.returncode, err_msg)
            if backup_file.exists():
                backup_file.unlink(missing_ok=True)
            raise RuntimeError(f"mysqldump failed: {err_msg}")

        gz_out.write(stdout)

    size_mb = backup_file.stat().st_size / (1024 * 1024)
    logger.info("Backup successfully completed! File: %s (%.2f MB)", backup_file.name, size_mb)

    # Prune stale backups
    prune_old_backups(output_dir, retention_days=retention_days)

    return backup_file


def prune_old_backups(output_dir: Path, retention_days: int) -> None:
    """Deletes backup archives older than retention_days."""
    now_ts = datetime.now(timezone.utc).timestamp()
    cutoff_seconds = retention_days * 86400

    pruned = 0
    for item in output_dir.glob("*_backup_*.sql.gz"):
        file_age = now_ts - item.stat().st_mtime
        if file_age > cutoff_seconds:
            logger.info("Pruning expired backup archive: %s", item.name)
            item.unlink(missing_ok=True)
            pruned += 1

    if pruned > 0:
        logger.info("Pruned %d expired backup archives.", pruned)


def main() -> None:
    parser = argparse.ArgumentParser(description="MariaDB / MySQL Automated Backup")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=BACKEND_DIR / "backups",
        help="Directory where backup files are saved (default: backend/backups)",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=7,
        help="Days to retain backup archives before automatic pruning (default: 7)",
    )

    args = parser.parse_args()

    try:
        perform_backup(output_dir=args.output_dir, retention_days=args.retention_days)
    except Exception as exc:
        logger.error("Database backup process encountered an error: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
