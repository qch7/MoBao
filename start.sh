#!/bin/bash

# ============================================================
#  MoBao - Linux/macOS Startup Script
#  Usage: chmod +x start.sh && ./start.sh
# ============================================================

set -e

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"

# 日志目录：按 年/月/日 组织，文件名带时间戳
LOG_DIR="$PROJECT_ROOT/logs/$(date +%Y)/$(date +%m)/$(date +%d)"
RUN_TS="$(date +%H-%M-%S)"
mkdir -p "$LOG_DIR"

echo ""
echo " _____ ______       ________      ________      ________      ________     ";
echo "|\   _ \  _   \    |\   __  \    |\   __  \    |\   __  \    |\   __  \    ";
echo "\ \  \\\__\ \  \   \ \  \|\  \   \ \  \|\ /_   \ \  \|\  \   \ \  \|\  \   ";
echo " \ \  \\|__| \  \   \ \  \\\  \   \ \   __  \   \ \   __  \   \ \  \\\  \  ";
echo "  \ \  \    \ \  \   \ \  \\\  \   \ \  \|\  \   \ \  \ \  \   \ \  \\\  \ ";
echo "   \ \__\    \ \__\   \ \_______\   \ \_______\   \ \__\ \__\   \ \_______\";
echo "    \|__|     \|__|    \|_______|    \|_______|    \|__|\|__|    \|_______|";
echo "                                                                           ";
echo "                                                                           ";
echo "                                                                           ";
echo ""
echo "  ============================================="
echo "    MoBao Startup Script"
echo "    Multi-modal AI Interactive Teaching Agent"
echo "  ============================================="
echo ""

# ==================================================
#  Step 1: Check Environment
# ==================================================
echo "[1/5] Checking environment..."

if ! command -v python3 &> /dev/null && ! command -v python &> /dev/null; then
    echo "[ERROR] Python not found. Please install Python 3.10+"
    exit 1
fi

PYTHON_CMD=$(command -v python3 2>/dev/null || command -v python 2>/dev/null)
if ! command -v node &> /dev/null; then
    echo "[ERROR] Node.js not found. Please install Node.js 18+"
    exit 1
fi

PYTHON_VER=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
NODE_VER=$(node --version 2>&1 | sed 's/v//')
echo "        Python: $PYTHON_VER"
echo "        Node.js: $NODE_VER"
echo "        [OK] Environment check passed"
echo ""

# ==================================================
#  Step 2: Check Backend .env Config
# ==================================================
echo "[2/5] Checking backend config..."

if [ ! -f "$PROJECT_ROOT/backend/.env" ]; then
    echo "[WARN] backend/.env not found!"
    echo "        Copying from .env.example..."
    if [ -f "$PROJECT_ROOT/backend/.env.example" ]; then
        cp "$PROJECT_ROOT/backend/.env.example" "$PROJECT_ROOT/backend/.env"
        echo "        [!] Created backend/.env"
        echo "        [!] Please edit DATABASE_URL and LLM_API_KEY before use!"
        echo ""
        read -p "        Press Enter to continue, or Ctrl+C to exit and edit config first..."
    else
        echo "[ERROR] .env.example not found. Please create backend/.env manually."
        exit 1
    fi
else
    echo "        [OK] backend/.env exists"
fi
echo ""

# ==================================================
#  Step 3: Install Backend Dependencies
# ==================================================
echo "[3/5] Checking backend Python dependencies..."

# Try conda first (match bat logic)
if command -v conda &> /dev/null; then
    echo "        Conda detected, trying to activate eduAgent..."
    CONDA_BASE=$(conda info --base 2>/dev/null)
    if [ -n "$CONDA_BASE" ] && [ -f "$CONDA_BASE/etc/profile.d/conda.sh" ]; then
        source "$CONDA_BASE/etc/profile.d/conda.sh"
    fi
    if conda activate eduAgent 2>/dev/null; then
        echo "        [OK] Activated Conda env: eduAgent"
    else
        echo "        [INFO] eduAgent env not found, using current Python"
    fi
else
    # Try venv
    if [ -f "$PROJECT_ROOT/backend/venv/bin/activate" ]; then
        echo "        venv detected, activating..."
        source "$PROJECT_ROOT/backend/venv/bin/activate"
        echo "        [OK] Activated venv"
    else
        echo "        [INFO] No virtual env detected, using system Python"
    fi
fi

# pip install commented out to match bat
# pip install -r "$PROJECT_ROOT/backend/requirements.txt" --quiet 2>/dev/null
echo ""

# ==================================================
#  Step 4: Install Frontend Dependencies
# ==================================================
echo "[4/5] Checking frontend Node.js dependencies..."

if [ ! -d "$PROJECT_ROOT/frontend/node_modules" ]; then
    echo "        node_modules not found, installing..."
    cd "$PROJECT_ROOT/frontend"
    npm install
    if [ $? -ne 0 ]; then
        echo "[ERROR] Frontend dependency install failed!"
        exit 1
    fi
else
    echo "        [OK] Frontend dependencies installed"
fi
echo ""

# ==================================================
#  Step 5: Start Services
# ==================================================
echo "[5/5] Starting services..."
echo ""
echo "  ============================================="
echo "    Backend API : http://localhost:8000"
echo "    Swagger UI  : http://localhost:8000/docs"
echo "    Frontend    : http://localhost:5173"
echo ""
echo "    Admin password: configure ADMIN_PASSWORD in backend/.env"
echo ""
echo "    Press Ctrl+C to stop all services"
echo "  ============================================="
echo ""

# Cleanup on exit
cleanup() {
    echo ""
    echo "Stopping all services..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    echo "[OK] All services stopped"
    exit 0
}
trap cleanup SIGINT SIGTERM

# Start backend - activate env in this process (same logic as bat's new-window activation)
cd "$PROJECT_ROOT/backend"
if [ -f "$PROJECT_ROOT/backend/venv/bin/activate" ]; then
    source "$PROJECT_ROOT/backend/venv/bin/activate"
    echo "[Backend] Starting FastAPI..."
    python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
elif [ -x "$PROJECT_ROOT/backend/venv/bin/python" ]; then
    echo "[Backend] Starting FastAPI..."
    "$PROJECT_ROOT/backend/venv/bin/python" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
else
    if command -v conda &> /dev/null; then
        CONDA_BASE=$(conda info --base 2>/dev/null)
        if [ -n "$CONDA_BASE" ] && [ -f "$CONDA_BASE/etc/profile.d/conda.sh" ]; then
            source "$CONDA_BASE/etc/profile.d/conda.sh"
            conda activate eduAgent 2>/dev/null || true
        else
            conda activate eduAgent 2>/dev/null || true
        fi
    fi
    echo "[Backend] Starting FastAPI..."
    python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
fi
BACKEND_PID=$!

# Wait for backend
echo "Waiting for backend to start (3s)..."
sleep 3

# Start frontend
cd "$PROJECT_ROOT/frontend"
echo "[Frontend] Starting Vite dev server..."
npm run dev 2>&1 | tee -a "$LOG_DIR/frontend_$RUN_TS.log" &
FRONTEND_PID=$!

echo ""
echo "[OK] All services started!"
echo "     Press Ctrl+C to stop the services."
echo ""

wait
