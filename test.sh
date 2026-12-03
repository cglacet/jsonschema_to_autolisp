#!/usr/bin/env bash
# Lance la suite de tests avec uv.
# Si VELISP n'est pas défini, le script tente de trouver un binaire VeLisp local.

set -euo pipefail
cd "$(dirname "$0")"

if [[ -z "${VELISP:-}" ]]; then
  for candidate in \
    "$HOME/velisp-0.8.0-linux-x64/velisp" \
    "$HOME/velisp/linux/velisp"
  do
    if [[ -x "$candidate" ]]; then
      export VELISP="$candidate"
      break
    fi
  done
fi

exec uv run --frozen --group dev pytest -v \
  --cov=jsonschema_to_autolisp \
  --cov-report=term-missing \
  --cov-report=xml \
  "$@"
