# Imagem do AI Anki Deck: Python + interface web local, sem dependências externas.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ANKICONNECT_URL=http://host.docker.internal:8765

WORKDIR /app

COPY . .

EXPOSE 8000

# O Anki roda no computador (fora do container) e conversa pelo AnkiConnect.
CMD ["python", "main.py", "--host", "0.0.0.0", "--port", "8000", "--no-browser"]
