@echo off
echo ============================================================
echo  DCT - Data Collection Tool - Local Development Startup
echo ============================================================

echo.
echo [1/4] Starting PostgreSQL and Redis via Docker...
docker-compose up -d db redis
timeout /t 5 /nobreak > nul

echo.
echo [2/4] Running Django migrations...
cd dct_backend
python manage.py migrate --noinput
python manage.py collectstatic --noinput --clear

echo.
echo [3/4] Starting Django backend (Daphne ASGI)...
start "DCT Backend" cmd /k "cd /d %~dp0dct_backend && daphne -b 0.0.0.0 -p 8000 config.asgi:application"

echo.
echo [4/4] Starting Celery worker and beat...
start "DCT Celery Worker" cmd /k "cd /d %~dp0dct_backend && celery -A celery worker -l info"
start "DCT Celery Beat" cmd /k "cd /d %~dp0dct_backend && celery -A celery beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler"

echo.
echo [5/5] Starting Next.js dashboard...
start "DCT Web Dashboard" cmd /k "cd /d %~dp0dct_web && npm run dev"

echo.
echo ============================================================
echo  All services started!
echo  Backend:   http://localhost:8000
echo  Dashboard: http://localhost:3000
echo  Admin:     http://localhost:8000/django-admin/
echo ============================================================
pause
