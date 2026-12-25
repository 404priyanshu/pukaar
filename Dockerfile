# One image with the web page and the server. Only the web page is open to the internet.

FROM node:26-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
# Node needs libatomic.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
COPY --from=web /usr/local/bin/node /usr/local/bin/node
WORKDIR /app/server
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY server/.python-version server/pyproject.toml server/uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY server/*.py ./
COPY --from=web /web/.next/standalone /app/web
COPY --from=web /web/.next/static /app/web/.next/static
COPY --from=web /web/public /app/web/public
COPY start.sh /app/start.sh
CMD ["bash", "/app/start.sh"]
