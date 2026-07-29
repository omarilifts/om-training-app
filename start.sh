#!/bin/bash
# Launch Omarion's Client App
VENV_PYTHON="/Users/thulleng/.hermes/hermes-agent/venv/bin/python3"
APP_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "💪 Omarion Training App"
echo "======================="
echo "Starting server..."
echo ""
echo "📱 On your phone (same WiFi): http://$(ipconfig getifaddr en0):8080"
echo "💻 On this computer:         http://localhost:8080"
echo ""
echo "🔑 Login: omarion / admin123"
echo ""
echo "Press Ctrl+C to stop."
echo ""

$VENV_PYTHON "$APP_DIR/app.py"
