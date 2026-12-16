#!/usr/bin/env bash
# Abre a interface do AI Anki Deck no navegador (Linux e macOS).
set -e

cd "$(dirname "$0")"

if ! docker info >/dev/null 2>&1; then
  echo "ERRO: o Docker nao esta instalado ou nao esta iniciado."
  exit 1
fi

URL="http://localhost:8000"
echo "Interface: $URL"
echo "Feche esta janela (Ctrl+C) para encerrar."

(sleep 3 && (xdg-open "$URL" >/dev/null 2>&1 || open "$URL" >/dev/null 2>&1 || true)) &

docker compose up
