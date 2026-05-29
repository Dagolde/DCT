# DCT — Data Collection Tool

A multi-tenant SaaS platform for structured field data collection. Built with Django, Next.js, and Flutter.

## Project Structure

```
DCT/
├── dct_backend/        # Django + DRF backend (Python)
├── dct_web/            # Next.js 14 web dashboard (TypeScript)
├── dct_mobile/         # Flutter mobile app (Dart)
├── docker-compose.yml  # Full stack local development
├── start-dev.bat       # Windows quick-start script
└── README.md
```

---

## Quick Start (Docker — Recommended)

### Prerequisites
- Docker Desktop installed and running
- Git

### 1. Clone and configure

```bash
git clone <your-repo-url>
cd DCT

# Copy and edit the backend environment file
copy dct_backend\.env.example dct_backend\.env
# Edit dct_backend\.env with your values (Grok API key, Firebase, etc.)
```

### 2. Start everything

```bash
docker-compose up --build
```

This starts:
- PostgreSQL on port 5432
- Redis on port 6379
- Django backend (Daphne ASGI) on port 8000
- Celery worker + beat
- Next.js dashboard on port 3000

### 3. Run migrations and create super admin

```bash
docker-compose exec backend python manage.py migrate
docker-compose exec backend python manage.py createsuperuser
```

### 4. Access the platform

| Service | URL |
|---|---|
| Web Dashboard | http://localhost:3000 |
| Backend API | http://localhost:8000/api/ |
| Django Admin | http://localhost:8000/django-admin/ |
| API Docs | http://localhost:8000/api/ (DRF browsable) |

---

## Manual Setup (Without Docker)

### Backend

```bash
cd dct_backend

# Create virtual environment
python3 -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env with your DATABASE_URL, REDIS_URL, etc.

# Run migrations
python manage.py migrate

# Create super admin
python manage.py createsuperuser

# Start backend (with WebSocket support)
daphne -b 0.0.0.0 -p 8000 config.asgi:application

# In separate terminals:
celery -A celery worker -l info
celery -A celery beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

### Web Dashboard

```bash
cd dct_web
npm install
npm run dev
# Open http://localhost:3000
```

### Flutter Mobile App

```bash
cd dct_mobile

# Install dependencies
flutter pub get

# Generate Drift database code
flutter pub run build_runner build --delete-conflicting-outputs

# Run on Android emulator or device
flutter run

# Note: Update lib/services/api_service.dart baseUrl for your server
# Android emulator: http://10.0.2.2:8000/api
# Physical device: http://<your-machine-ip>:8000/api
```

---

## Environment Variables

### Backend (`dct_backend/.env`)

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | change-me |
| `DEBUG` | Debug mode | True |
| `DATABASE_URL` | PostgreSQL connection string | postgres://... |
| `REDIS_URL` | Redis connection string | redis://localhost:6379/0 |
| `CORS_ALLOWED_ORIGINS` | Allowed CORS origins | http://localhost:3000 |
| `GROK_API_KEY` | Grok AI API key for reports | |
| `FIREBASE_CREDENTIALS_PATH` | Path to Firebase service account JSON | |
| `R2_ENDPOINT_URL` | Cloudflare R2 / S3 endpoint | |
| `R2_ACCESS_KEY` | S3 access key | |
| `R2_SECRET_KEY` | S3 secret key | |
| `R2_BUCKET_NAME` | S3 bucket for exports | dct-exports |
| `PAYSTACK_SECRET_KEY` | Paystack secret key | sk_test_... |
| `PAYSTACK_PUBLIC_KEY` | Paystack public key | pk_test_... |
| `EMAIL_HOST_PASSWORD` | SMTP password | |

### Web Dashboard (`dct_web/.env.local`)

| Variable | Description | Default |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Backend API URL | http://localhost:8000/api |
| `NEXT_PUBLIC_WS_URL` | WebSocket URL | ws://localhost:8000 |

---

## Architecture

```
┌─────────────────┐    HTTPS/WSS    ┌──────────────────────────┐
│  Next.js Web    │ ◄──────────────► │  Django + Daphne (ASGI)  │
│  Dashboard      │                  │  Port 8000               │
└─────────────────┘                  └──────────┬───────────────┘
                                                │
┌─────────────────┐    HTTPS        ┌──────────▼───────────────┐
│  Flutter Mobile │ ◄──────────────► │  PostgreSQL + Redis      │
│  App            │                  │  Celery Workers          │
└─────────────────┘                  └──────────────────────────┘
```

### User Tiers

| User Type | Access | Login |
|---|---|---|
| Super Admin | Full platform management | `/login` (no org slug) |
| Org Admin | Full org dashboard | `/admin/login` (with org slug) |
| Org User | Role-restricted dashboard | `/admin/login` (with org slug) |
| Agent | Flutter mobile app only | Mobile app (org slug + username) |

### Built-in Org Admin Roles

| Role | Permissions |
|---|---|
| Owner (org_admin) | All sections |
| Manager | forms, submissions, agents, analytics, reports, exports |
| Data_Reviewer | submissions, exports |
| Analytics_Viewer | analytics |
| Agent_Manager | agents |

---

## API Reference

Base URL: `http://localhost:8000/api/`

All protected endpoints require: `Authorization: Bearer <access_token>`

### Auth
```
POST /api/auth/register/          # Register new organization
POST /api/auth/login/             # Login (all user types)
POST /api/auth/agent/login/       # Agent login (mobile)
POST /api/auth/logout/            # Logout (blacklist token)
POST /api/auth/token/refresh/     # Refresh access token
POST /api/auth/verify-email/      # Verify email address
PUT  /api/auth/change-password/   # Change password
GET  /api/profile/                # Get profile
PATCH /api/profile/               # Update profile + FCM token
```

### WebSockets
```
ws://localhost:8000/ws/admin/analytics/          # Live analytics
ws://localhost:8000/ws/notifications/{user_id}/  # Push notifications
```

---

## Deployment to Production

### Server Requirements
- Ubuntu 22.04 LTS (recommended)
- 2+ CPU cores, 4GB+ RAM
- PostgreSQL 16, Redis 7
- Nginx as reverse proxy
- SSL certificate (Let's Encrypt)

### Production Checklist
- [ ] Set `DEBUG=False` in `.env`
- [ ] Set a strong `SECRET_KEY`
- [ ] Configure `ALLOWED_HOSTS` with your domain
- [ ] Set up SSL/TLS (Nginx + Certbot)
- [ ] Configure `CORS_ALLOWED_ORIGINS` with your domain
- [ ] Set up Cloudflare R2 or AWS S3 for file storage
- [ ] Configure SendGrid for transactional email
- [ ] Add Grok AI API key
- [ ] Add Firebase service account for FCM
- [ ] Set up database backups
- [ ] Configure Nginx to proxy `/api/` and `/ws/` to Daphne
- [ ] Add Paystack webhook URL in your Paystack dashboard: `https://yourdomain.com/api/billing/webhook/`

### Nginx Configuration (example)
```nginx
server {
    listen 443 ssl;
    server_name yourdomain.com;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
    }
}
```

---

## Flutter Mobile — Production Build

```bash
# Android APK
flutter build apk --release

# Android App Bundle (for Play Store)
flutter build appbundle --release

# iOS (requires Mac + Xcode)
flutter build ios --release
```

Update `lib/services/api_service.dart` `baseUrl` to your production domain before building.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Django 4.2, Django REST Framework, Daphne |
| Database | PostgreSQL 16 |
| Cache/Queue | Redis 7, Celery |
| WebSockets | Django Channels |
| Auth | JWT (djangorestframework-simplejwt) |
| AI Reports | Grok AI API |
| Push Notifications | Firebase Cloud Messaging |
| File Storage | Cloudflare R2 / AWS S3 |
| Web Dashboard | Next.js 14, TypeScript, Tailwind CSS |
| Mobile App | Flutter 3, Drift (SQLite) |
| Password Hashing | Argon2 |
#   D C T  
 