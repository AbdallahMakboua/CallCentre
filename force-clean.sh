#!/bin/bash
set -e

echo "=========================================="
echo "FORCE CLEAN - Removing ALL Docker Data"
echo "=========================================="

cd infra/docker

echo ""
echo "Step 1: Stopping and removing containers..."
docker compose down --remove-orphans || true

echo ""
echo "Step 2: Listing current volumes..."
docker volume ls | grep -E "(postgres|redis|servicedesk|docker)" || echo "No matching volumes found"

echo ""
echo "Step 3: Force removing specific volumes..."
docker volume rm docker_postgres_data -f 2>/dev/null || echo "postgres_data volume not found or already removed"
docker volume rm docker_redis_data -f 2>/dev/null || echo "redis_data volume not found or already removed"

echo ""
echo "Step 4: Removing ALL volumes defined in docker-compose..."
docker compose down -v --remove-orphans

echo ""
echo "Step 5: Verifying volumes are gone..."
docker volume ls | grep -E "(postgres|redis|servicedesk|docker)" || echo "✓ All volumes removed successfully"

echo ""
echo "Step 6: Removing any dangling volumes..."
docker volume prune -f

echo ""
echo "Step 7: Building fresh images (no cache)..."
docker compose build --no-cache

echo ""
echo "Step 8: Starting services..."
docker compose up -d

echo ""
echo "Step 9: Waiting for services to initialize..."
sleep 15

echo ""
echo "Step 10: Checking logs..."
echo "=========================================="
echo "API Logs:"
echo "=========================================="
docker compose logs api | tail -30

echo ""
echo "=========================================="
echo "Postgres Logs:"
echo "=========================================="
docker compose logs postgres | tail -20

echo ""
echo "=========================================="
echo "Service Status:"
echo "=========================================="
docker compose ps

echo ""
echo "=========================================="
echo "DONE!"
echo "=========================================="
