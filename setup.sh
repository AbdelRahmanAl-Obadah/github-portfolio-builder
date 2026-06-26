#!/usr/bin/env bash
# ============================================================
# GitHub Portfolio Builder — Quick Setup Script
# ============================================================
# Usage: bash setup.sh
# ============================================================

set -e

PYTHON=${PYTHON:-python3}
VENV_DIR=".venv"

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   GitHub Portfolio Builder — Setup       ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# ── Python version check ──────────────────────────────────
PY_VERSION=$($PYTHON -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "✔  Python $PY_VERSION detected"

REQUIRED_MAJOR=3
REQUIRED_MINOR=12
ACTUAL_MAJOR=$(echo $PY_VERSION | cut -d. -f1)
ACTUAL_MINOR=$(echo $PY_VERSION | cut -d. -f2)

if [ "$ACTUAL_MAJOR" -lt "$REQUIRED_MAJOR" ] || \
   ([ "$ACTUAL_MAJOR" -eq "$REQUIRED_MAJOR" ] && [ "$ACTUAL_MINOR" -lt "$REQUIRED_MINOR" ]); then
    echo "✘  Python 3.12+ required (got $PY_VERSION)"
    exit 1
fi

# ── Virtual environment ───────────────────────────────────
if [ ! -d "$VENV_DIR" ]; then
    echo "→  Creating virtual environment..."
    $PYTHON -m venv "$VENV_DIR"
fi

# Activate
source "$VENV_DIR/bin/activate" 2>/dev/null || source "$VENV_DIR/Scripts/activate" 2>/dev/null || true
echo "✔  Virtual environment activated"

# ── Dependencies ──────────────────────────────────────────
echo "→  Installing dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "✔  Dependencies installed"

# ── Ollama check ─────────────────────────────────────────
echo ""
if command -v ollama &>/dev/null; then
    echo "✔  Ollama found"
    echo "   Tip: Make sure a model is pulled:  ollama pull qwen2.5"
else
    echo "⚠  Ollama not found — install from https://ollama.ai"
    echo "   The tool will still work but AI generation will be skipped."
fi

# ── GitHub CLI check ─────────────────────────────────────
if command -v gh &>/dev/null; then
    if gh auth status &>/dev/null; then
        echo "✔  GitHub CLI authenticated"
    else
        echo "⚠  GitHub CLI found but not authenticated — run: gh auth login"
    fi
else
    echo "⚠  GitHub CLI not found — install from https://cli.github.com"
    echo "   Use --dry-run to test without GitHub upload."
fi

# ── Config reminder ───────────────────────────────────────
echo ""
echo "══════════════════════════════════════════════"
echo "  Next steps:"
echo ""
echo "  1. Edit config.yaml and set your GitHub username"
echo "  2. Point 'projects.folder' to your projects directory"
echo "  3. Run:  python main.py --dry-run   (safe test)"
echo "  4. Run:  python main.py             (full upload)"
echo "══════════════════════════════════════════════"
echo ""
