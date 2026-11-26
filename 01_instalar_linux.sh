#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
bash instalar_runtime_linux.sh
while true; do
  read -r -p 'Instacalao das dependencias concluida com sucesso, deseja realizar a configuracao da Aplicacao (S/N): ' answer
  case "$answer" in
    [sS]|[sS][iI][mM]) exec bash 02_configurar_linux.sh ;;
    [nN]|[nN][aA][oO]) printf '%s\n' 'Desta forma, você precisa executar o arquivo "02_configurar_linux.sh" manualmente, para prosseguir com a configuracao!'; exit 0 ;;
    *) echo "Responda S ou N." ;;
  esac
done
