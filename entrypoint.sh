#!/bin/sh
# Production boot: migrate, seed the demo if the DB is empty (seed is
# idempotent), index vectors, make sure the AI quality page has a run,
# then serve. On Render's free tier the disk is ephemeral, so this runs
# on every redeploy/restart and the demo data resets — by design.
set -e
cd "$(dirname "$0")"

python manage.py migrate --noinput
python manage.py seed
python manage.py index_vectors
if ! python manage.py shell -c "import sys; from desk.models import EvalRun; sys.exit(0 if EvalRun.objects.exists() else 1)"; then
  python manage.py run_evaluation
fi

# One worker: free tier is 512 MB and the embedding model + sklearn +
# pandas are heavy. Threads handle the demo traffic fine.
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-10000}" \
  --workers 1 --threads 4 --timeout 120
