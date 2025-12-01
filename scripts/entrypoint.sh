#!/bin/bash
# ML Platform Entrypoint

SETTINGS=$DJANGO_SETTINGS_MODULE

echo "=========================================="
echo ">>> ML Platform Entrypoint Başladı"
echo "=========================================="

# ---------------------------------------------------------
# DB Migrate
# ---------------------------------------------------------
if [[ "$MIGRATE_DB" = true || "$MIGRATE_DB" = True ]]; then
  echo ">>> Migrating database..."
  python manage.py migrate --settings=$SETTINGS
fi

# ---------------------------------------------------------
# Static Files
# ---------------------------------------------------------
if [[ "$COLLECT_STATIC" = true || "$COLLECT_STATIC" = True ]]; then
  echo ">>> Collecting static files..."
  python manage.py collectstatic --noinput --settings=$SETTINGS
fi

# ---------------------------------------------------------
# INIT DEV DATA
# ---------------------------------------------------------
if [[ "$INIT_DEV_DATA" = true || "$INIT_DEV_DATA" = True ]]; then
  echo ">>> Loading dev data..."
  # python manage.py shell -c "exec(open('scripts/dev-data.py').read())" --settings=$SETTINGS
fi

# ---------------------------------------------------------
# COMMAND RUN (watchmedo destekli)
# ---------------------------------------------------------
case "$1" in
  chill)
    echo ">>> Chill mode aktif (container canlı tutuluyor)"
    ;;

  *)
    echo ">>> Running: $@"
    exec "$@"
    ;;
esac

while true; do sleep 18000; done
