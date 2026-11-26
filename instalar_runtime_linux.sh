#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
root="$PWD"
[[ "$(uname -m)" == x86_64 ]] || { echo 'Este pacote requer Linux x86-64.'; exit 1; }
tools="$root/.tools/uv"
mkdir -p "$tools"
if [[ ! -x "$tools/uv" ]]; then
  curl --fail --location --proto '=https' --tlsv1.2 'https://github.com/astral-sh/uv/releases/download/0.13.9/uv-x86_64-unknown-linux-gnu.tar.gz' -o "$tools/uv.tar.gz"
  printf '%s  %s\n' 'a7fbaff2b9a271d85c1bdb540941090fd1ce011797b4abeb48e4dcd39c2471d5' "$tools/uv.tar.gz" | sha256sum --check -
  tar -xzf "$tools/uv.tar.gz" -C "$tools" --strip-components=1 uv-x86_64-unknown-linux-gnu/uv
  rm -- "$tools/uv.tar.gz"
fi
export UV_PYTHON_INSTALL_DIR="$root/.python" UV_PYTHON_BIN_DIR="$root/.tools/bin" UV_PYTHON_INSTALL_BIN=0 UV_NO_MODIFY_PATH=1 UV_CACHE_DIR="$root/.cache/uv" PLAYWRIGHT_BROWSERS_PATH="$root/.browsers"
export UV_PYTHON_INSTALL_REGISTRY=0 UV_PYTHON_NO_REGISTRY=1
"$tools/uv" python install 3.14
runtime="$("$tools/uv" python find --system --managed-python 3.14)"
[[ "$(realpath "$runtime")" == "$root/.python/"* ]] || { echo 'Python fora do projeto; interrompido.'; exit 1; }
[[ ! -L "$root/.venv" ]] || { echo 'Ambiente .venv vinculado; interrompido.'; exit 1; }
"$tools/uv" venv --clear --seed --python "$runtime" "$root/.venv"
"$tools/uv" pip install --python "$root/.venv/bin/python" -r requirements.txt
"$root/.venv/bin/python" dependencias_linux.py
"$root/.venv/bin/python" -m playwright install chromium
"$root/.venv/bin/python" -c 'import runtime_projeto; runtime_projeto.registrar()'
