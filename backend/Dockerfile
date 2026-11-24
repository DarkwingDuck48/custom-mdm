# syntax=docker/dockerfile:1

FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# uv из официального образа (совпадает с версией в проекте).
COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /uvx /bin/

WORKDIR /app

# Прямые интеграции Oracle (D-11) подключаются через extras; в MVP — пусто.
ARG EXTRAS=""

# Зависимости отдельным слоем (кэш не инвалидируется при правке исходников).
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# Исходники, миграции и установка самого проекта.
COPY src ./src
COPY alembic.ini ./
COPY alembic ./alembic
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"

# Entrypoint: авто-применение миграций (alembic upgrade head) перед командой.
# sed — страховка от CRLF в скрипте (Windows-чекаут).
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh
ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]

EXPOSE 8000

CMD ["uvicorn", "mdm.main:app", "--host", "0.0.0.0", "--port", "8000"]
