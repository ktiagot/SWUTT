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
# CPU-only PyTorch by default (the default Linux wheel bundles CUDA, several GB).
# GPU image: --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cu121
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir torch torchvision --index-url ${TORCH_INDEX_URL} \
    && pip install --no-cache-dir -r requirements.txt
COPY --chown=appuser:appuser . .
# .cache keeps the CLIP weights downloaded on first start (mount a volume there)
RUN mkdir -p models data /home/appuser/.cache \
    && chown -R appuser:appuser models data /home/appuser/.cache
USER appuser
# Same port as local development
ENV API_PORT=5050
EXPOSE 5050
HEALTHCHECK --interval=30s --timeout=3s --start-period=90s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5050/health').read()"
CMD ["python", "api_swu.py"]
