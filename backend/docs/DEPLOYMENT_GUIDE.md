# Shikhbe Shobai LMS — Production Deployment Guide

A battle-tested, enterprise-grade deployment manual for running the **Shikhbe Shobai LMS** in high-availability production environments (Ubuntu 22.04 / 24.04 LTS, Debian 12, or comparable Linux VPS instances).

---

## 1. Architecture Overview

```
                                      [ Internet ]
                                           │
                                  (Cloudflare CDN / DNS)
                                           │ HTTPS (443)
                             ┌─────────────┴─────────────┐
                             │       Nginx Reverse       │
                             │      Proxy & SSL/TLS      │
                             └─────────────┬─────────────┘
                                           │
                    ┌──────────────────────┴──────────────────────┐
                    │                                             │
          Proxy Pass (127.0.0.1:3000)                   Proxy Pass (127.0.0.1:8000)
                    │                                             │
         ┌──────────▼──────────┐                       ┌──────────▼──────────┐
         │   Next.js 15 App    │                       │  FastAPI (Uvicorn)  │
         │ (PM2 / Node 20 LTS) │                       │ (Systemd Service)   │
         └─────────────────────┘                       └──────────┬──────────┘
                                                                  │
                                                        SQLAlchemy (Pool 25/50)
                                                                  │
                                                       ┌──────────▼──────────┐
                                                       │ MariaDB 10.11 / 11+ │
                                                       │   (127.0.0.1:3306)  │
                                                       └─────────────────────┘
```

---

## 2. Server Prerequisites

### Recommended Minimum Hardware Specs
- **CPU:** 2 vCPUs (4 vCPUs recommended for > 2,000 concurrent students)
- **RAM:** 4 GB RAM (8 GB recommended for MariaDB caching & background workers)
- **Storage:** 40+ GB NVMe SSD
- **OS:** Ubuntu 22.04 LTS / 24.04 LTS

### 2.1 System Packages Installation
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl wget git build-essential nginx certbot python3-certbot-nginx \
                    mariadb-server mariadb-client pkg-config python3-dev \
                    python3-venv python3-pip libmariadb-dev-compat libmariadb-dev
```

### 2.2 Node.js 20 LTS Installation (for Next.js Frontend)
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs
sudo npm install -g pm2
```

---

## 3. Database Initialization & Hardening

### 3.1 MariaDB Production Hardening
Run the security wizard:
```bash
sudo mysql_secure_installation
```
- Set root password: Yes
- Remove anonymous users: Yes
- Disallow root login remotely: Yes
- Remove test database: Yes
- Reload privilege tables: Yes

### 3.2 Create Database & Dedicated Least-Privilege User
```sql
sudo mysql -u root -p

CREATE DATABASE shikhbe_shobai_lms_prod
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'shikhbe_prod_user'@'localhost' IDENTIFIED BY 'YOUR_STRONG_32_CHAR_PASSWORD';

GRANT ALL PRIVILEGES ON shikhbe_shobai_lms_prod.* TO 'shikhbe_prod_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

---

## 4. Backend Deployment (FastAPI)

### 4.1 Create Dedicated Application User & Clone Repository
```bash
sudo useradd -m -s /bin/bash shikhbe
sudo su - shikhbe

git clone https://github.com/organization/shikhbe_shobai_ctrlZ_backend.git /home/shikhbe/app
cd /home/shikhbe/app/backend
```

### 4.2 Python Virtual Environment & Dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install gunicorn uvicorn[standard]
```

### 4.3 Configure Production Environment Variables
Copy and customize `.env.production.example`:
```bash
cp .env.production.example .env
nano .env
```
Generate strong random keys for security:
```bash
python3 -c "import secrets; print('JWT_SECRET_KEY=' + secrets.token_urlsafe(64))"
```

### 4.4 Run Database Migrations & Initial Data
```bash
# Run all Alembic schema migrations
alembic upgrade head

# Create Initial Super Admin
python scripts/create_admin.py --email admin@shikhbeshobai.com --password "Admin#Secure2026"

# Seed Categories, Platform Settings, Demo Data (Optional for staging/production)
python scripts/seed_demo_data.py
```

### 4.5 Systemd Service for Backend
Create `/etc/systemd/system/shikhbe-backend.service`:
```ini
[Unit]
Description=Shikhbe Shobai LMS FastAPI Backend
After=network.target mariadb.service
Wants=mariadb.service

[Service]
Type=simple
User=shikhbe
Group=shikhbe
WorkingDirectory=/home/shikhbe/app/backend
EnvironmentFile=/home/shikhbe/app/backend/.env
ExecStart=/home/shikhbe/app/backend/.venv/bin/gunicorn app.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 127.0.0.1:8000 \
    --access-logfile /home/shikhbe/logs/backend_access.log \
    --error-logfile /home/shikhbe/logs/backend_error.log \
    --timeout 120 \
    --keep-alive 5

Restart=always
RestartSec=5s
LimitNOFILE=65535

[Install]
WantedBy=multi-user.target
```

Enable and start the service:
```bash
mkdir -p /home/shikhbe/logs
sudo systemctl daemon-reload
sudo systemctl enable shikhbe-backend
sudo systemctl start shikhbe-backend
sudo systemctl status shikhbe-backend
```

---

## 5. Frontend Deployment (Next.js 15)

### 5.1 Build the Next.js Production Bundle
```bash
cd /home/shikhbe/app
npm install --production=false
NEXT_PUBLIC_API_URL="https://api.shikhbeshobai.com/api/v1" npm run build
```

### 5.2 Process Manager (PM2) Configuration
Create `/home/shikhbe/app/ecosystem.config.js`:
```javascript
module.exports = {
  apps: [
    {
      name: "shikhbe-frontend",
      cwd: "/home/shikhbe/app",
      script: "node_modules/next/dist/bin/next",
      args: "start -p 3000",
      instances: "max",
      exec_mode: "cluster",
      env: {
        NODE_ENV: "production",
        PORT: 3000,
      },
    },
  ],
};
```

Start frontend with PM2:
```bash
pm2 start ecosystem.config.js
pm2 save
pm2 startup systemd -u shikhbe --hp /home/shikhbe
```

---

## 6. Nginx & SSL/TLS Configuration

Create `/etc/nginx/sites-available/shikhbeshobai.conf`:
```nginx
# Rate Limiting Zones
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=30r/s;
limit_req_zone $binary_remote_addr zone=auth_limit:10m rate=5r/s;

# Upstream definitions
upstream backend_api {
    server 127.0.0.1:8000;
    keepalive 32;
}

upstream frontend_next {
    server 127.0.0.1:3000;
    keepalive 32;
}

# Main Application Server (Next.js Frontend)
server {
    server_name shikhbeshobai.com www.shikhbeshobai.com;

    # Security Headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    # Static assets caching
    location /_next/static/ {
        proxy_pass http://frontend_next;
        proxy_cache_valid 200 365d;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }

    location / {
        proxy_pass http://frontend_next;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

# API Subdomain (FastAPI Backend)
server {
    server_name api.shikhbeshobai.com;

    client_max_body_size 50M;

    location / {
        limit_req zone=api_limit burst=50 nodelay;

        proxy_pass http://backend_api;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        proxy_connect_timeout 10s;
    }

    # Strict rate limiting on authentication routes
    location /api/v1/auth/ {
        limit_req zone=auth_limit burst=10 nodelay;

        proxy_pass http://backend_api;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable site & provision Let's Encrypt SSL:
```bash
sudo ln -s /etc/nginx/sites-available/shikhbeshobai.conf /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

sudo certbot --nginx -d shikhbeshobai.com -d www.shikhbeshobai.com -d api.shikhbeshobai.com
```

---

## 7. Automated Backups & Maintenance

### 7.1 Daily Cron for Database Backup
Set up daily midnight compressed backups:
```bash
crontab -e -u shikhbe
```
Add:
```cron
0 2 * * * /home/shikhbe/app/backend/.venv/bin/python /home/shikhbe/app/backend/scripts/backup_db.py --output-dir /var/backups/shikhbe --retention-days 14 >> /home/shikhbe/logs/backup.log 2>&1
```

---

## 8. Post-Deployment Verification Checklist

| Checkpoint | Target Endpoint | Verification Method | Expected Result |
| :--- | :--- | :--- | :--- |
| **API Health** | `GET https://api.shikhbeshobai.com/api/v1/health` | `curl -i` | `200 OK`, `status: "ok"` |
| **Database Pool** | `GET https://api.shikhbeshobai.com/api/v1/health/db` | `curl -i` | `200 OK`, `database: "connected"` |
| **Frontend SSR** | `GET https://shikhbeshobai.com` | Browser / curl | `200 OK`, Prerendered HTML |
| **SSL Strictness** | Qualys SSL Labs Test | Browser | **A+ Rating** |
| **Security Headers** | SecurityHeaders.com | Browser | `X-Content-Type`, `HSTS` active |
| **E2E Test Suite** | Backend Host CLI | `pytest tests -v` | **75 passed (100%)** |
