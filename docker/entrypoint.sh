#!/bin/sh
set -eu
# Wait for the configured database and create missing tables only.
# Existing rows/tables are never dropped or reset by this command.
attempt=0
until flask --app run.py init-db; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 30 ]; then
        echo "Database initialization failed after 30 attempts." >&2
        exit 1
    fi
    echo "Database is not ready yet (attempt ${attempt}/30); retrying in 2 seconds..." >&2
    sleep 2
done
exec "$@"
