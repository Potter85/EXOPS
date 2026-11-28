#!/bin/sh
set -eu
umask 077
command -v node >/dev/null && command -v npm >/dev/null && command -v git >/dev/null && command -v secret-tool >/dev/null && command -v xdg-open >/dev/null || { echo 'Installa Node.js >=22.12, npm, git, libsecret-tools e xdg-utils.' >&2; exit 1; }
node -e 'const [a,b]=process.versions.node.split(".").map(Number); if(a<22||(a===22&&b<12))process.exit(1)' || { echo 'Node.js >=22.12 richiesto' >&2; exit 1; }
base=${XDG_DATA_HOME:-$HOME/.local/share}/exops
mkdir -p "$base"
chmod 700 "$base"
dir=$base/siwc-devkit
if [ ! -d "$dir/.git" ]; then
  git clone https://github.com/openai/sign-in-with-chatgpt-devkit.git "$dir"
fi
cd "$dir"
printf 'DevKit commit: '; git rev-parse HEAD
printf 'Licenza del DevKit: %s/LICENSE\n' "$dir"
npm ci --ignore-scripts
npm run build -w @siwc/local
printf '\nSDK pronto. Torna alla directory EXOPS ed esegui ./exops ai-login\n'
