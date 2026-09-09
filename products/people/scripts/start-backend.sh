#!/bin/sh
set -eu
python -m migrations.runner
python -c "from services.initial_admin import provision_initial_admin; provision_initial_admin()"
exec gunicorn --bind 0.0.0.0:5000 --workers "${GUNICORN_WORKERS:-2}" --threads "${GUNICORN_THREADS:-4}" --timeout "${GUNICORN_TIMEOUT:-120}" app:app
