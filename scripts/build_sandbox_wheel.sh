#!/usr/bin/env bash
# Construit la roue Python utilisée par le bac à sable Pyodide.

set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p docs/assets
rm -f docs/assets/jsonschema_to_autolisp*.whl docs/assets/sandbox-wheel.json

out_dir=$(mktemp -d)
trap 'rm -rf "$out_dir"' EXIT

uv build --quiet --wheel --out-dir "$out_dir"

wheel=$(find "$out_dir" -maxdepth 1 -name 'jsonschema_to_autolisp-*.whl' -print -quit)
if [[ -z "$wheel" ]]; then
  echo "Roue introuvable après uv build." >&2
  exit 1
fi

cp "$wheel" docs/assets/
printf '{"wheel": "%s"}\n' "$(basename "$wheel")" > docs/assets/sandbox-wheel.json
