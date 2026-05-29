# DCT

**Multi-tenant field data collection platform** built for organizations that need scalable form management, mobile agents, analytics, and real-time reporting.

DCT combines:

* **Django + DRF** backend
* **Next.js** admin dashboard
* **Flutter** mobile app
* **PostgreSQL + Redis**
* **WebSockets + Celery**
* **AI-powered reporting**

---

## Features

* Multi-tenant organization architecture
* Dynamic form builder
* Offline-capable Flutter mobile app
* Real-time analytics & notifications
* Role-based access control
* AI-generated reports
* File uploads & cloud storage
* JWT authentication
* WebSocket live updates
* Background task processing with Celery

---

# Tech Stack

| Layer         | Technology             |
| ------------- | ---------------------- |
| Backend       | Django, DRF, Daphne    |
| Frontend      | Next.js 14, TypeScript |
| Mobile        | Flutter                |
| Database      | PostgreSQL             |
| Queue & Cache | Redis + Celery         |
| Realtime      | Django Channels        |
| Auth          | JWT                    |
| Storage       | Cloudflare R2 / AWS S3 |

---

# Project Structure

```bash
DCT/
├── dct_backend/      # Django backend
├── dct_web/          # Next.js dashboard
├── dct_mobile/       # Flutter mobile app
├── docker-compose.yml
└── README.md
```

---

# Quick Start

## Clone the project

```bash
git clone https://github.com/yourusername/DCT.git
cd DCT
```

---

## Environment Setup

Create backend environment file:

```bash
copy dct_backend\.env.example dct_backend\.env
```

Update required values:

```env
SECRET_KEY=
DATABASE_URL=
REDIS_URL=
GROK_API_KEY=
PAYSTACK_SECRET_KEY=
```

---

# Run With Docker

```bash
docker-compose up --build
```

---

## Apply migrations

```bash
docker-compose exec backend python manage.py migrate
```

---

## Create admin user

```bash
docker-compose exec backend python manage.py createsuperuser
```

---

# Local URLs

| Service      | URL                                |
| ------------ | ---------------------------------- |
| Dashboard    | http://localhost:3000              |
| API          | http://localhost:8000/api          |
| Django Admin | http://localhost:8000/django-admin |

---

# Manual Development Setup

## Backend

```bash
cd dct_backend

python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt

python manage.py migrate

daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

Run Celery in another terminal:

```bash
celery -A celery worker -l info
```

---

## Frontend

```bash
cd dct_web

npm install
npm run dev
```

---

## Mobile App

```bash
cd dct_mobile

flutter pub get

flutter run
```

---

# Authentication Roles

| Role        | Access                      |
| ----------- | --------------------------- |
| Super Admin | Full platform access        |
| Org Admin   | Organization management     |
| Org User    | Restricted dashboard access |
| Agent       | Mobile-only access          |

---

# Realtime Features

```txt
/ws/admin/analytics/
/ws/notifications/{user_id}/
```

---

# Production Checklist

* Set `DEBUG=False`
* Configure `ALLOWED_HOSTS`
* Enable HTTPS
* Configure PostgreSQL & Redis
* Configure Cloudflare R2 / S3
* Configure Firebase FCM
* Configure Paystack webhooks
* Set up backups

---

# Deployment

Recommended stack:

* Ubuntu 22.04
* Nginx
* PostgreSQL 16
* Redis 7
* Docker

---

# Mobile Production Build

```bash
flutter build apk --release
```

or

```bash
flutter build appbundle --release
```

---

# License

MIT License

---

# Author

Built by the DCT team.
