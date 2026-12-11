#!/usr/bin/env bash
# AgentFlow One-click Dev Script (macOS / Linux)
# Usage: bash scripts/dev-all.sh

set -e
REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
BACKEND_DIR="$REPO_ROOT/backend"
FRONTEND_DIR="$REPO_ROOT/frontend"

# 1. Check dependencies
if [ ! -d "$BACKEND_DIR/.venv" ]; then
    echo -e "\033[31m[ERROR] Backend virtual environment not found.\033[0m"
    echo -e "\033[33mPlease run: cd backend; python3 -m venv .venv; source .venv/bin/activate; pip install -r requirements-lite.txt\033[0m"
    exit 1
fi
if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
    echo -e "\033[31m[ERROR] Frontend dependencies not installed.\033[0m"
    echo -e "\033[33mPlease run: cd frontend; npm install\033[0m"
    exit 1
fi

# 2. Check ports
for port in 8001 5173; do
    if lsof -i :$port -sTCP:LISTEN -t >/dev/null ; then
        pid=$(lsof -i :$port -sTCP:LISTEN -t)
        proc=$(ps -p $pid -o comm=)
        echo -e "\033[31m[ERROR] Port $port is already in use! Process: $proc, PID: $pid\033[0m"
        exit 1
    fi
done

echo -e "\033[32mEnvironment checks passed. Starting services...\033[0m"

# 3. Start processes
trap 'kill 0' INT TERM EXIT

(cd "$BACKEND_DIR" && ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload 2>&1 | sed 's/^/[backend] /' &)
(cd "$FRONTEND_DIR" && npm run dev 2>&1 | sed 's/^/[frontend] /' &)

echo "Press Ctrl+C to stop all services"
wait