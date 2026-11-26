#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
[[ -x .venv/bin/python ]] || { echo "Execute 01_instalar_linux.sh antes deste passo."; exit 1; }
.venv/bin/python configurar_hibrido.py
while true; do
  read -r -p 'Configuracao do sistema concluida com sucesso, deseja realizar a Analise e Coleta Inicial das Informacoes (S/N): ' answer
  case "$answer" in
    [sS]|[sS][iI][mM]) exec bash 05_historico_linux.sh ;;
    [nN]|[nN][aA][oO]) printf '%s\n' 'Desta forma, você precisa executar o arquivo "05_historico_linux.sh" manualmente, para prosseguir com a analise dos dados e finalizar a configuracao!'; exit 0 ;;
    *) echo "Responda S ou N." ;;
  esac
done
