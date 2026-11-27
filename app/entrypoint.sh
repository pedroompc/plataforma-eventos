#!/bin/sh
set -e

# Cria apenas as tabelas internas do Django (login, sessões, admin).
# As tabelas da equipe NÃO são tocadas (models com managed = False).
python manage.py migrate --noinput

# Cria o usuário administrador na primeira vez (ignora se já existir)
python manage.py createsuperuser --noinput 2>/dev/null || true

python manage.py runserver 0.0.0.0:8000
