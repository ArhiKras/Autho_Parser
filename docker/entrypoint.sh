#!/usr/bin/env bash
set -euo pipefail

# Settings
# DISPLAY is exported from Dockerfile as default, keep here for clarity
export DISPLAY=${DISPLAY:-:99}
XVFB_W=1280
XVFB_H=800
XVFB_D=24

# Start Xvfb
echo "Starting Xvfb on ${DISPLAY}..."
Xvfb ${DISPLAY} -screen 0 ${XVFB_W}x${XVFB_H}x${XVFB_D} -nolisten tcp &

# Start a lightweight window manager
fluxbox &

# Start x11vnc (VNC on 5900)
echo "Starting x11vnc on :0 and port 5900..."
x11vnc -display ${DISPLAY} -nopw -forever -rfbport 5900 -shared -ncache 10 -ncache_cr -quiet &

# Start noVNC on 6080 mapping to VNC 5900
echo "Starting noVNC on 6080..."
websockify --web=/usr/share/novnc/ 6080 localhost:5900 &

# Run the app
echo "Launching parser..."
exec python -m src.main



