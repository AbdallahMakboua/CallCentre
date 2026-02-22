#!/bin/bash
set -e

echo "==================================="
echo "Starting ServiceDesk Backend"
echo "==================================="

# Only run migrations if SKIP_MIGRATIONS is not set
if [ "${SKIP_MIGRATIONS}" != "true" ]; then
    echo "Waiting for database to be ready..."
    sleep 5

    echo "Running database migrations..."
    alembic upgrade head

    if [ $? -eq 0 ]; then
        echo "✓ Migrations completed successfully"
    else
        echo "✗ Migrations failed!"
        exit 1
    fi
else
    echo "⊘ Skipping migrations (SKIP_MIGRATIONS=true)"
fi

echo "Starting application..."
exec "$@"
