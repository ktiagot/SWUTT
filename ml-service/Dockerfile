# ml-service: card recognition API (FastAPI, FastSAM, CLIP, OpenCV)
#
# The card index (data/) and model weights (models/) are NOT baked into the
# image: mount them (see docker-compose.yml) or build them with
# scripts/update_card_index.py inside the container.

FROM python:3.10-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1001 -s /bin/bash appuser

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser . .
RUN mkdir -p models data && chown -R appuser:appuser models data

USER appuser
# Same port as local development
ENV API_PORT=5050
EXPOSE 5050

HEALTHCHECK --interval=30s --timeout=3s --start-period=90s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5050/health').read()"

CMD ["python", "api_swu.py"]
