#!/usr/bin/env bash
# Fast sanity check — not the published numbers.
set -euo pipefail
export PYTHONUNBUFFERED=1
cd "$(dirname "$0")/.."
source .venv/bin/activate
python -m bench download
docker compose up -d
python -m bench wait
python -m bench run --platforms neo4j,memgraph,falkordb,age --quick
python -m bench report
echo "Smoke run finished. Use scripts/run_all.sh for the ≥100-iteration numbers."
