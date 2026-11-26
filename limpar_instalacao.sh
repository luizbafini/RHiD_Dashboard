#!/usr/bin/env bash
set -euo pipefail
target="$1"; token="$2"; parent="$3"; log="$4"; secure="$5"; key="${6:-}"
trap 'printf "%s\n" "Limpeza não concluída. Confira arquivos em uso e permissões: $target" > "$log"' ERR
[[ -n "$target" && "$target" != / && "$target" != "$HOME" && ! -L "$target" && "$(realpath -- "$target")" == "$target" ]]
[[ "$(cat -- "$target/.desinstalacao_token")" == "$token" ]]
while kill -0 "$parent" 2>/dev/null; do sleep 1; done
cd /tmp
if [[ "$secure" == 1 ]]; then
  find -P "$target" -xdev -type f -links 1 -exec shred --iterations=1 --zero -- {} +
fi
if [[ -n "$key" ]]; then [[ "$key" == *.key && -f "$key" && ! -L "$key" ]]; if [[ "$secure" == 1 && "$(stat -c %h -- "$key")" == 1 ]]; then shred --iterations=1 --zero -- "$key"; fi; rm -- "$key"; fi
rm -rf --one-file-system -- "$target"
printf '%s\n' 'Pasta da aplicação removida. Snapshots, nuvem e backups externos não foram apagados.' > "$log"
