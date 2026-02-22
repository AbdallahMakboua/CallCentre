#!/bin/bash
set -e

echo "=========================================="
echo "Resetting Docker Environment"
echo "=========================================="

cd infra/docker

echo ""
echo "Step 1: Stopping all containers..."
docker compose down

echo ""
echo "Step 2: Removing volumes (database will be wiped)..."
docker compose down -v

echo ""
echo "Step 3: Removing any orphaned containers..."
docker compose down --remove-orphans

echo ""
echo "Step 4: Pruning Docker system (optional - removes unused data)..."
read -p "Do you want to prune unused Docker data? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    docker system prune -f
fi

echo ""
echo "Step 5: Rebuilding images..."
docker compose build --no-cache

echo ""
echo "Step 6: Starting services..."
docker compose up -d

echo ""
echo "=========================================="
echo "Waiting for services to start..."
echo "=========================================="
sleep 10

echo ""
echo "Checking service status..."
docker compose ps

echo ""
echo "=========================================="
echo "Checking API logs for migration status..."
echo "=========================================="
docker compose logs api | tail -20

echo ""
echo "=========================================="
echo "Setup complete!"
echo "=========================================="
echo ""
echo "Services:"
echo "  - Frontend: http://localhost:3000"
echo "  - API: http://localhost:8000"
echo "  - API Docs: http://localhost:8000/docs"
echo "  - Mailhog: http://localhost:8025"
echo "  - Flower: http://localhost:5555"
echo ""
echo "To view logs:"
echo "  docker compose -f infra/docker/docker-compose.yml logs -f"
echo ""
