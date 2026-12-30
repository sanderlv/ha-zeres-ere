FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers

COPY requirements.txt /tmp/requirements.txt
RUN apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 \
 && pip install --no-cache-dir -r /tmp/requirements.txt \
 && playwright install --with-deps --only-shell chromium \
 && rm -rf /var/lib/apt/lists/*

COPY app /app
WORKDIR /app

LABEL io.hass.type="app" io.hass.arch="amd64|aarch64"

CMD ["python", "main.py"]
