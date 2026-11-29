# syntax=docker/dockerfile:1
# Dockerfile: RelayQA in one image — stage "web" builds web/dist with Node, stage "app" is the Python
# server that serves the API and that folder from one port. Data lives outside the image: PostgreSQL in its own
# container, the pasted attachments in the /data volume. The two base images are named by digest, and the server's
# packages install from api/requirements.lock by their hashes, and the app's Debian packages upgrade from Debian's
# archive as it stood at DEBIAN_SNAPSHOT: the same commit builds the same image. A red Security scan moves one of them
# by hand (CONTRIBUTING.md § Before a merge).

# node:24-slim
FROM node:24-slim@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530 AS web
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# "Connect an agent" imports the plugin's names from its own files: these three alone, so a skill's
# edit does not rebuild the UI
COPY plugin/.mcp.json /src/plugin/.mcp.json
COPY plugin/.codex-plugin/mcp.json /src/plugin/.codex-plugin/mcp.json
COPY .claude-plugin/marketplace.json /src/.claude-plugin/marketplace.json
RUN npm run build
# The UI's third-party notices, made from the packages this stage installed.
RUN node thirdPartyNotices.mjs > /src/web-notices.txt

# python:3.14-slim
FROM python:3.14-slim@sha256:22eafb370920ad8b429e0aec3fff433e0669968519f5d60469d83729c138b28b AS python

# api/requirements.lock, made from api/requirements.txt inside the image's own Python, since a package's markers differ
# between Windows and Linux. The lock it starts from keeps every pin requirements.txt does not change.
FROM python AS compile
WORKDIR /api
COPY api/requirements.txt api/requirements-dev.txt api/requirements.lock ./
RUN pip install --no-cache-dir --root-user-action=ignore "$(grep '^pip-tools==' requirements-dev.txt | tr -d '\r')" \
    && CUSTOM_COMPILE_COMMAND="docker build --target lock --output api ." \
       pip-compile --quiet --generate-hashes --strip-extras --output-file=requirements.lock requirements.txt
FROM scratch AS lock
COPY --from=compile /api/requirements.lock /

FROM python AS app
# Debian's fixes reach the image the day Debian publishes them, not when the base image is next rebuilt.
ARG DEBIAN_SNAPSHOT=20261127T000000Z
RUN apt-get update --snapshot "$DEBIAN_SNAPSHOT" \
    && apt-get upgrade --yes --snapshot "$DEBIAN_SNAPSHOT" \
    && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RELAYQA_DATA_DIR=/data
WORKDIR /app/api
COPY api/requirements.lock ./
# Wheels alone: a package built from its source would fetch build tools that no hash checks. Then pip goes: the server
# never runs it, and the copies it vendors carry holes of their own.
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.lock \
    && pip uninstall --yes --root-user-action=ignore pip
# The server's third-party notices, made from what pip installed; the script stays out of the image.
RUN --mount=type=bind,source=tools/third_party_notices.py,target=/tmp/third_party_notices.py \
    mkdir -p /app/THIRD_PARTY_NOTICES && python /tmp/third_party_notices.py > /app/THIRD_PARTY_NOTICES/server.txt
COPY api/ ./
# The bell's words: the server words a notifications message from the UI's own file.
COPY web/src/i18n/bell.json /app/web/src/i18n/bell.json
# The product's name, from the UI's own file: the server draws it in a message's head and its titles.
COPY web/src/lib/product.json /app/web/src/lib/product.json
COPY --from=web /src/web/dist /app/web/dist
# The license and every third party's notice travel with the image.
COPY LICENSE /app/LICENSE
COPY --from=web /src/web-notices.txt /app/THIRD_PARTY_NOTICES/web.txt
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin relayqa \
    && mkdir -p /data && chown relayqa /data
USER relayqa
EXPOSE 8765
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=2).status != 200)"]
# No access log: a link's secret is in its path. The tool's own request log writes a failed or slow request by its
# route's template alone (`app.main`).
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765", "--no-access-log"]
