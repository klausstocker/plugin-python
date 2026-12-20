FROM scratch AS shared-package
# Build the reusable helpers separately; the runtime has no /app/shared source tree.
COPY pyproject.toml README.md /
COPY plugins/programming/shared /plugins/programming/shared
COPY examples/Python /examples/Python
COPY examples/CPP /examples/CPP
COPY examples/SQL /examples/SQL
COPY plugins/programming/resources/plugins/Cpp/helpers.h plugins/programming/resources/plugins/Cpp/helpers.c /plugins/programming/resources/plugins/Cpp/

FROM scratch AS application
COPY app /app/app
COPY core/*.py /app/core/
COPY plugins/programming/*.py /app/plugins/programming/
COPY examples /app/examples
# Includes the vendored Ace editor for browsers without internet access.
COPY plugins/programming/resources /app/resources
COPY core/resources /app/resources
COPY plugins/programming/shared/helpers.py /app/resources/plugins/Python/helpers.py
COPY scripts/build_examples_docs.py /app/scripts/build_examples_docs.py
COPY scripts/*.sh    /scripts/
COPY README.md DEPENDENCIES.md /app/

FROM python:3.14.11-slim-trixie
ARG PLUGIN_BUILD_HASH=unknown
LABEL maintainer="Klaus Stocker"
LABEL description="PythonCppPlugin"
LABEL org.opencontainers.image.revision="${PLUGIN_BUILD_HASH}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLUGIN_FILE_STORAGE_DIR=/data/files \
    HOME=/tmp \
    CPP_SERVICEPATH=/plugincpp \
    SERVICEPATH=/pluginpython \
    RESOURCE_DIR=/app/resources \
    PLUGIN_BUILD_HASH=${PLUGIN_BUILD_HASH}

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libjpeg62-turbo zlib1g openssl libssl3t64 \
    nano less dos2unix curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check

RUN --mount=type=bind,from=shared-package,target=/package \
    cp -a /package /tmp/shared-package && \
    pip install --no-cache-dir --no-deps /tmp/shared-package && pip check && \
    rm -rf /tmp/shared-package

COPY --from=application / /
RUN python scripts/build_examples_docs.py --output /app/resources/plugins/Python/examples.html && \
    python -c "from pathlib import Path; import re; h='${PLUGIN_BUILD_HASH}'; replacements={'resources/plugins/Python/PythonConfigScript.js':'PYTHON_CONFIG_SCRIPT_COMMIT_HASH','resources/plugins/Python/PythonScript.js':'PYTHON_SCRIPT_COMMIT_HASH','resources/plugins/Cpp/CppConfigScript.js':'CPP_CONFIG_SCRIPT_COMMIT_HASH','resources/plugins/Cpp/CppScript.js':'CPP_SCRIPT_COMMIT_HASH'}; [Path(path).write_text(re.sub(r'const ' + const + r' = \"[^\"]*\";', 'const ' + const + ' = \"' + h + '\";', Path(path).read_text())) for path, const in replacements.items()]" && \
    dos2unix /scripts/*.sh && chmod 755 /scripts/*.sh && \
    install -d -o 10001 -g 10001 -m 0700 /data/files

USER 10001:10001

HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 CMD bash /scripts/healthcheck.sh

EXPOSE 8080
CMD ["uvicorn", "plugins.programming.main:app", "--host", "0.0.0.0", "--port", "8080"]
