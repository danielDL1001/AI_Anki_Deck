@echo off
title AI Anki Deck

echo ==========================================
echo           AI Anki Deck
echo ==========================================
echo.

docker info >nul 2>&1

if errorlevel 1 (
    echo ERRO: O Docker Desktop nao esta iniciado.
    echo.
    echo Abra o Docker Desktop e aguarde ele iniciar.
    echo Depois execute este arquivo novamente.
    pause
    exit
)

echo Abrindo a interface em http://localhost:8000
echo Feche esta janela para encerrar o programa.
echo.

start "" http://localhost:8000
docker compose up

echo.
echo Programa encerrado.
pause
