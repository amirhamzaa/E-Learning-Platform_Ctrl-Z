"""Initial Admin Seeding Script for Shikhbe Shobai LMS.

Creates a superuser / administrative account with verified email and active status.
Usage:
    python scripts/create_admin.py --email admin@shikhbeshobai.com --password "AdminPass123!" --name "System Administrator"
"""

import argparse
from datetime import datetime, timezone
import random
import sys
from pathlib import Path

# Ensure backend root is on sys.path
backend_root = Path(__file__).resolve().parent.parent
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

from app.core.security import hash_password, validate_password_strength
from app.db.session import SessionLocal
from app.models.user import AuditLog, User, UserProfile, UserRole, UserStatus


def generate_admin_code() -> str:
    """Generate a unique admin code e.g. ADM-10001."""
    return f"ADM-{random.randint(10000, 99999)}"


def create_admin(email: str, password: str, full_name: str) -> None:
    """Create or report existence of an administrator user."""
    # Validate password strength
    is_valid, reason = validate_password_strength(password)
    if not is_valid:
        print(f"[-] Error: Password does not meet security requirements: {reason}")
        sys.exit(1)

    db = SessionLocal()
    try:
        existing_user = db.query(User).filter(User.email == email.lower().strip()).first()
        if existing_user:
            print(f"[!] User with email '{email}' already exists (ID: {existing_user.id}, Role: {existing_user.role.value}).")
            return

        now = datetime.now(timezone.utc)
        admin_user = User(
            public_code=generate_admin_code(),
            email=email.lower().strip(),
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            email_verified_at=now,
        )
        db.add(admin_user)
        db.flush()

        profile = UserProfile(
            user_id=admin_user.id,
            full_name=full_name.strip(),
            headline="System Administrator",
            country="Bangladesh",
        )
        db.add(profile)

        audit = AuditLog(
            actor_user_id=admin_user.id,
            actor_role="admin",
            action="admin_seed_created",
            entity_type="user",
            entity_id=admin_user.id,
            after_state={
                "email": admin_user.email,
                "role": admin_user.role.value,
                "status": admin_user.status.value,
            },
        )
        db.add(audit)

        db.commit()
        print(f"[+] Admin successfully created!")
        print(f"    ID:          {admin_user.id}")
        print(f"    Public Code: {admin_user.public_code}")
        print(f"    Email:       {admin_user.email}")
        print(f"    Role:        {admin_user.role.value}")
        print(f"    Status:      {admin_user.status.value}")
    except Exception as e:
        db.rollback()
        print(f"[-] Failed to create admin: {e}")
        sys.exit(1)
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed initial admin account for Shikhbe Shobai LMS.")
    parser.add_argument("--email", default="admin@shikhbeshobai.com", help="Admin email address")
    parser.add_argument("--password", default="Admin#Secure2026", help="Admin account password")
    parser.add_argument("--name", default="Super Admin", help="Full name of administrator")
    args = parser.parse_args()

    create_admin(email=args.email, password=args.password, full_name=args.name)


if __name__ == "__main__":
    main()
