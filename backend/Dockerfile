FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.16 /uv /bin/uv
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-dev

USER nobody
CMD [".venv/bin/uvicorn", "main:create_app", "--factory", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
