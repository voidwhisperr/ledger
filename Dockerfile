FROM python:3.12-slim

WORKDIR /app
COPY *.py /app/
COPY requirements.txt /app/requirements.txt
COPY assets /app/assets

RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r /app/requirements.txt

ENV GT_BIND=0.0.0.0 \
    GT_PORT=8766 \
    GT_DATA_DIR=/app/data \
    PYTHONUNBUFFERED=1

RUN mkdir -p /app/data && useradd --system --uid 10001 --home /app ledger \
    && chown -R ledger:ledger /app
VOLUME ["/app/data"]
EXPOSE 8766

USER ledger
CMD ["python3", "/app/game_tracker.py"]
