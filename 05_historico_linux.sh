#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
[[ -x .venv/bin/python ]] || { echo "Execute 01_instalar_linux.sh antes deste passo."; exit 1; }
[[ -f .postgresql/ativo.json ]] || { echo "Execute 02_configurar_linux.sh antes deste passo."; exit 1; }
.venv/bin/python carga_inicial.py
while true; do
  read -r -p 'Todas as configuracoes concluidas com sucesso, deseja abrir a Aplicacao (S/N): ' answer
  case "$answer" in
    [sS]|[sS][iI][mM]) exec bash 03_iniciar_linux.sh ;;
    [nN]|[nN][aA][oO]) printf '%s\n' 'Desta forma, você precisa executar o arquivo "03_iniciar_linux.sh" manualmente, para inicializar o sistema!'; exit 0 ;;
    *) echo "Responda S ou N." ;;
  esac
done
