#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
[[ -x .venv/bin/python ]] || { echo "Execute 01_instalar_linux.sh antes deste passo."; exit 1; }
exec .venv/bin/python desinstalar_dashboard.py
