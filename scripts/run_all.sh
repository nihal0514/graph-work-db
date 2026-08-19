#!/usr/bin/env bash
set -euo pipefail
export PYTHONUNBUFFERED=1
cd "$(dirname "$0")/.."

if [[ ! -d .venv ]]; then
  python3.12 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -q --upgrade pip
python -m pip install -q -r requirements.txt

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example. Fill in COGNODB_URI and COGNODB_PASSWORD, then re-run."
fi

python -m bench download
docker compose up -d
python -m bench wait
python -m bench run --platforms neo4j,memgraph,falkordb,age

if grep -q 'YOUR-INSTANCE' .env 2>/dev/null || ! grep -q '^COGNODB_PASSWORD=.\+' .env; then
  echo
  echo "CognoDB credentials are not set. Local engines are done."
  echo "Create a free c0 instance at https://console.cognodb.com/signup,"
  echo "put COGNODB_URI and COGNODB_PASSWORD in .env, then:"
  echo "  source .venv/bin/activate && python -m bench run --platforms cognodb"
  echo "  python -m bench report"
else
  python -m bench run --platforms cognodb
fi

python -m bench report
echo
echo "Results: README.md  (tables)  charts/*.png"
