#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
PORT="${PORT:-8000}"

if [ ! -x .venv/bin/python ]; then
    echo "Virtual environment not found. Run: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
    exit 1
fi

echo "Configuring PostgreSQL..."
if psql -U "$USER" -d postgres -c 'select 1' >/dev/null 2>&1; then
    echo "Using local PostgreSQL through the Unix socket as user $USER."
    createdb school_bus_tracker >/dev/null 2>&1 || true
    export POSTGRES_HOST=""
    export POSTGRES_PORT=""
    export POSTGRES_USER="$USER"
    export POSTGRES_PASSWORD=""
elif docker compose version >/dev/null 2>&1; then
    echo "Starting PostgreSQL with Docker Compose..."
    docker compose up -d db >/dev/null
    for _ in $(seq 1 30); do
        if docker compose exec -T db pg_isready -U school_demo -d school_bus_tracker >/dev/null 2>&1; then
            break
        fi
        sleep 1
    done
    export POSTGRES_HOST="127.0.0.1"
    export POSTGRES_PORT="5433"
    export POSTGRES_USER="school_demo"
    export POSTGRES_PASSWORD="school_demo"
elif docker --version >/dev/null 2>&1; then
    echo "Starting PostgreSQL with Docker..."
    if ! docker ps --format '{{.Names}}' | grep -qx school_bus_tracker_db; then
        docker rm -f school_bus_tracker_db >/dev/null 2>&1 || true
        docker run --name school_bus_tracker_db \
            -e POSTGRES_DB=school_bus_tracker \
            -e POSTGRES_USER=school_demo \
            -e POSTGRES_PASSWORD=school_demo \
            -p 5433:5432 \
            -d postgres:16-alpine >/dev/null
    fi
    for _ in $(seq 1 45); do
        if docker exec school_bus_tracker_db pg_isready -U school_demo -d school_bus_tracker >/dev/null 2>&1; then
            break
        fi
        sleep 1
    done
    export POSTGRES_HOST="127.0.0.1"
    export POSTGRES_PORT="5433"
    export POSTGRES_USER="school_demo"
    export POSTGRES_PASSWORD="school_demo"
else
    echo "No usable PostgreSQL or Docker installation was found."
    exit 1
fi

echo "Applying migrations and loading demo data..."
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py seed_demo

echo "Starting GPS simulator..."
.venv/bin/python manage.py simulate_tracking --interval 2 --speed-scale 18 &
SIMULATOR_PID=$!
cleanup() {
    kill "$SIMULATOR_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Dashboard: http://127.0.0.1:${PORT}/"
.venv/bin/python manage.py runserver "127.0.0.1:${PORT}"
