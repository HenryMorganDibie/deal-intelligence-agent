# API image is built on GitHub Actions and transferred to Hetzner; never build it on the 1 GB host.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    DEAL_INTEL_DATA_DIR=/tmp/deal-intel-data

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt "uvicorn[standard]>=0.30.0,<1" \
    && useradd --create-home --uid 10001 app \
    && mkdir -p /tmp/deal-intel-data /var/cache/deal-intel-store \
    && chown -R app:app /app /tmp/deal-intel-data /var/cache/deal-intel-store

COPY --chown=app:app api /app/api
COPY --chown=app:app src /app/src
COPY --chown=app:app docs /app/docs

USER app

EXPOSE 8080

CMD ["sh", "-c", "uvicorn api.index:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*'"]
