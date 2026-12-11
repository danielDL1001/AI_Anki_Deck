#!/usr/bin/env bash
# Gera um executável único com PyInstaller (Linux e macOS).
set -e

cd "$(dirname "$0")"

if [ ! -d .venv-build ]; then
  python3 -m venv .venv-build
fi

. .venv-build/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-build.txt

pyinstaller --clean --noconfirm --onefile --console --name AI_Anki_Deck --add-data "web:web" main.py

echo
echo "Executavel gerado em dist/AI_Anki_Deck"
