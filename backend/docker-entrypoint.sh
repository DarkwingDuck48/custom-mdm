#!/bin/sh
# Точка входа backend: применяет миграции БД и запускает переданную команду.
set -e

# Авто-применение миграций можно отключить (например, для будущего worker):
#   MDM_RUN_MIGRATIONS=false
if [ "${MDM_RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "[entrypoint] applying database migrations: alembic upgrade head"
  alembic upgrade head
fi

exec "$@"
