#!/bin/sh
# Se ejecuta cada vez que arranca el contenedor.
set -e

# 1. Aplica migraciones pendientes de la base de datos.
python manage.py migrate --noinput

# 2. Si se definieron DJANGO_SUPERUSER_EMAIL y DJANGO_SUPERUSER_PASSWORD, crea el
#    superadmin de plataforma (si ya existe, no hace nada).
if [ -n "$DJANGO_SUPERUSER_EMAIL" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
  python manage.py createsuperuser --noinput 2>/dev/null && echo "Superadmin creado: $DJANGO_SUPERUSER_EMAIL" || true
fi

exec "$@"
