#!/usr/bin/env bash
# Instala a imagem Docker do AI Anki Deck (Linux e macOS).
set -e

cd "$(dirname "$0")"

if ! docker info >/dev/null 2>&1; then
  echo "ERRO: o Docker nao esta instalado ou nao esta iniciado."
  echo "Instale o Docker Desktop (macOS) ou o Docker Engine (Linux) e tente de novo."
  exit 1
fi

echo "Construindo a imagem do AI Anki Deck..."
docker compose build
echo
echo "Instalacao concluida. Execute ./iniciar.sh para usar."
