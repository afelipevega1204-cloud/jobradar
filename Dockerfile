FROM mcr.microsoft.com/playwright/python:v1.47.0-jammy

ENV DEBIAN_FRONTEND=noninteractive TZ=America/Bogota DISPLAY=:99 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
        xvfb x11vnc novnc websockify nginx supervisor fluxbox tzdata fonts-dejavu \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /tmp/nginx /tmp/supervisor && chmod -R 777 /tmp /app \
    && chmod -R a+rX /usr/share/novnc

EXPOSE 7860
CMD ["supervisord", "-c", "/app/deploy/supervisord.conf"]
