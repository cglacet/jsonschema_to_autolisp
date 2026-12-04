#!/usr/bin/env bash
# Installe un binaire VeLisp Linux pour les tests d'exécution.
set -euo pipefail

version="${VELISP_VERSION:-0.8.0}"
asset="velisp-${version}-linux-x64.tar.xz"
base_url="https://github.com/ten0s/velisp/releases/download/${version}"
install_dir="${VELISP_INSTALL_DIR:-${RUNNER_TEMP:-/tmp}/velisp-${version}}"

mkdir -p "$install_dir"
curl --fail --silent --show-error --location \
  "${base_url}/${asset}" \
  --output "${install_dir}/${asset}"
curl --fail --silent --show-error --location \
  "${base_url}/velisp-${version}-sha256sum.txt" \
  --output "${install_dir}/velisp.sha256"

(
  cd "$install_dir"
  sha256sum --check --ignore-missing velisp.sha256
  tar --extract --xz --file "$asset"
)

binary="${install_dir}/velisp-${version}-linux-x64/velisp"
"$binary" --no-dcl --version

if [[ -n "${GITHUB_ENV:-}" ]]; then
  echo "VELISP=${binary}" >> "$GITHUB_ENV"
fi

echo "VeLisp installé : ${binary}"
