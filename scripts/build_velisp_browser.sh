#!/usr/bin/env bash
# Construit le bundle navigateur VeLisp et copie l'artefact dans docs/assets.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
repo="${VELISP_REPO:-https://github.com/cglacet/velisp.git}"
ref="${VELISP_REF:-96847dd62293272985a5da2627466ebff650ee6c}"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "node et npm sont requis pour construire le bundle VeLisp." >&2
  exit 1
fi

if [[ -n "${VELISP_DIR:-}" ]]; then
  source_dir="$(cd "$VELISP_DIR" && pwd)"
else
  source_dir="$root/.cache/velisp"
  if [[ ! -d "$source_dir/.git" ]]; then
    git clone "$repo" "$source_dir"
  fi
  git -C "$source_dir" fetch origin
  git -C "$source_dir" checkout --detach "$ref"
fi

npm ci --prefix "$source_dir/browser" --no-audit --no-fund
npm --prefix "$source_dir/browser" run build

install -m 0644 "$source_dir/dist/velisp.min.js" "$root/docs/assets/velisp.min.js"
install -m 0644 "$source_dir/dist/LICENSE" "$root/docs/assets/velisp.LICENSE.txt"

echo "Bundle VeLisp installé dans docs/assets/velisp.min.js"
