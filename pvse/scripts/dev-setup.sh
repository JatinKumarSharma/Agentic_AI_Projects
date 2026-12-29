#!/usr/bin/env bash
# PVSE Development Environment Setup
set -euo pipefail

echo "Setting up PVSE development environment..."

# Create .env if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating .env from .env.example..."
    cp .env.example .env 2>/dev/null || cat > .env <<EOF
APP_ENV=development
API_PORT=8000
LOG_LEVEL=DEBUG
DATABASE_URL=postgresql+asyncpg://pvse:pvse@localhost:5432/pvse
REDIS_URL=redis://localhost:6379/0
EOF
fi

# Install Python dependencies
echo "Installing Python dependencies..."
uv sync --dev --test

# Install Node.js dependencies for renderer
echo "Installing Node.js dependencies..."
cd renderer && npm install && cd ..

# Run database migrations
echo "Running database migrations..."
uv run alembic upgrade head

echo "Development environment setup complete!"
echo "Run 'make dev' to start the development server."