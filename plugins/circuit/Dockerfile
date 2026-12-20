FROM python:3.14.11-slim-trixie

ARG PLUGIN_BUILD_HASH=unknown
LABEL description="CircuitPlugin" \
      org.opencontainers.image.revision="${PLUGIN_BUILD_HASH}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RESOURCE_DIR=/app/resources \
    PLUGIN_BUILD_HASH=${PLUGIN_BUILD_HASH}

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    openssl libssl3t64 zlib1g \
    && rm -rf /var/lib/apt/lists/*

COPY plugins/circuit/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check

COPY core /app/core
COPY plugins/circuit/*.py /app/plugins/circuit/
COPY plugins/circuit/resources /app/resources

RUN python - <<'PY'
import json
import os
from pathlib import Path

root = Path(os.environ["RESOURCE_DIR"]) / "plugins" / "Circuit"
revision = json.dumps(os.environ["PLUGIN_BUILD_HASH"])
for script, constant in (
    ("CircuitScript.js", "CIRCUIT_SCRIPT_COMMIT_HASH"),
    ("CircuitConfigScript.js", "CIRCUIT_CONFIG_SCRIPT_COMMIT_HASH"),
):
    path = root / script
    text = path.read_text(encoding="utf-8")
    default = f'const {constant} = "unknown";'
    if default not in text:
        raise SystemExit(f"Build hash placeholder is missing in {path}")
    path.write_text(text.replace(default, f"const {constant} = {revision};", 1), encoding="utf-8")
PY

USER 10001:10001

HEALTHCHECK --interval=10s --timeout=5s --start-period=15s \
    CMD ["python", "-c", "from urllib.request import urlopen; assert urlopen('http://127.0.0.1:8080/plugincircuit/ping', timeout=3).read() == b'pong'"]
EXPOSE 8080
CMD ["uvicorn", "plugins.circuit.main:app", "--host", "0.0.0.0", "--port", "8080"]
