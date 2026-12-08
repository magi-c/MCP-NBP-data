FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev && mkdir -p /data

ENV MCP_TRANSPORT=streamable-http \
    HOST=0.0.0.0 \
    PORT=8000 \
    NBP_DATA_CACHE=/data/cache.db

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "mcp-nbp-data"]