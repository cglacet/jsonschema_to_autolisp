#!/usr/bin/env bash
# Lance une analyse SonarQube locale sans token (admin/admin).

set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker est requis pour SonarQube local." >&2
  exit 1
fi

uv run --frozen ruff check --output-format=json --output-file=ruff-report.json .
uv run --frozen pytest --cov=jsonschema_to_autolisp --cov-report=xml

docker compose -f docker-compose.sonar.yml up -d sonarqube

printf 'Attente de SonarQube'
ready=0
for _ in $(seq 1 60); do
  if curl -fsS http://localhost:9000/api/system/status 2>/dev/null | grep -q '"status":"UP"'; then
    printf '\nSonarQube est prêt.\n'
    ready=1
    break
  fi
  printf '.'
  sleep 5
done

if [[ "$ready" -ne 1 ]]; then
  echo "SonarQube n'a pas démarré dans le délai imparti." >&2
  exit 1
fi

docker compose -f docker-compose.sonar.yml run --rm scanner
