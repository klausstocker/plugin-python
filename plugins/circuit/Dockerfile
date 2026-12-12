FROM python:3.14.8-slim-trixie

ARG PLUGIN_BUILD_HASH=unknown
LABEL description="CircuitPlugin" \
      org.opencontainers.image.revision="${PLUGIN_BUILD_HASH}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RESOURCE_DIR=/app/resources

WORKDIR /app

COPY plugins/circuit/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check

COPY core /app/core
COPY plugins/circuit/*.py /app/plugins/circuit/
COPY plugins/circuit/resources /app/resources

HEALTHCHECK --interval=10s --timeout=5s --start-period=15s \
    CMD ["python", "-c", "from urllib.request import urlopen; assert urlopen('http://127.0.0.1:8080/plugincircuit/ping', timeout=3).read() == b'pong'"]
EXPOSE 8080
CMD ["uvicorn", "plugins.circuit.main:app", "--host", "0.0.0.0", "--port", "8080"]
