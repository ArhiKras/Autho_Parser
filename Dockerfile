# syntax=docker/dockerfile:1

FROM python:3.13-slim

WORKDIR /app

# Headful support: install Xvfb, x11vnc, fluxbox and noVNC
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        xvfb x11vnc fluxbox novnc websockify \
        wget curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# System deps already included in base image for Playwright

# Copy only requirements first for better caching
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir playwright \
    && playwright install --with-deps chromium

# Copy source
COPY . .

# Entrypoint to run VNC/noVNC, Xvfb and the app
COPY docker/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh

# Environment
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DISPLAY=:99

# Set default URL via env, can be overridden by .env
ENV URL="https://www.avito.ru/"

# Expose VNC and noVNC
EXPOSE 5900 6080

# Run with visible browser via virtual display and VNC
CMD ["/entrypoint.sh"]


