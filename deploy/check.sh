#!/usr/bin/env bash
#
# Проверки backend: линтер, границы модулей и тесты.
#
# Запуск из любого каталога:
#   bash deploy/check.sh
#
# Требуется `uv` (https://docs.astral.sh/uv/). Первый запуск дотянет
# dev/test-зависимости. Скрипт выполняет все шаги и возвращает ненулевой
# код, если хотя бы одна проверка упала.
set -uo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
backend_dir="$root_dir/backend"

status=0

run_step() {
  local name="$1"
  shift
  echo
  echo "==> ${name}"
  if "$@"; then
    echo "-- ok: ${name}"
  else
    echo "-- FAILED: ${name}" >&2
    status=1
  fi
}

cd "$backend_dir"

run_step "ruff (линт)"        uv run --all-groups ruff check .
run_step "import-linter"      uv run --all-groups lint-imports
run_step "pytest (тесты)"     uv run --all-groups pytest -q

echo
if [ "$status" -eq 0 ]; then
  echo "Все проверки пройдены."
else
  echo "Есть неуспешные проверки." >&2
fi
exit "$status"
