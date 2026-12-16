"""Servidor local da interface. Serve a página e a API JSON.

A interface é uma página web: abre no navegador padrão no computador e
também pode ser acessada pelo navegador de um celular na mesma rede
(use ``--host 0.0.0.0``).
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from anki_client import (
    DEFAULT_TIMEOUT,
    DEFAULT_URL,
    AnkiClient,
    AnkiConnectError,
    parse_timeout,
)
from deck_service import DeckService, build_export, parse_filter

WEB_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "web"

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}

MAX_BODY_BYTES = 2 * 1024 * 1024


class ApiError(Exception):
    """Erro que deve chegar ao usuário com uma mensagem clara."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


def _client(payload: dict[str, Any]) -> AnkiClient:
    url = payload.get("url") or DEFAULT_URL
    timeout = payload.get("timeout", DEFAULT_TIMEOUT)
    try:
        return AnkiClient(str(url), parse_timeout(timeout))
    except AnkiConnectError as exc:
        raise ApiError(str(exc)) from exc


def handle_api(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Executa a ação pedida pela interface e devolve um dicionário JSON."""
    if path == "/api/info":
        return {"default_url": DEFAULT_URL, "default_timeout": DEFAULT_TIMEOUT}

    client = _client(payload)

    try:
        if path == "/api/test":
            return {"version": client.check_connection()}

        if path == "/api/import":
            text = payload.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ApiError("Cole ao menos um nome de deck antes de continuar.")
            logs: list[str] = []
            summary = DeckService(client).ensure_decks(text, logs.append)
            return {"logs": logs, "summary": summary}

        if path == "/api/export":
            raw_filter = payload.get("filter") or ""
            if not isinstance(raw_filter, str):
                raise ApiError("O filtro deve ser um texto.")
            prefixes = parse_filter(raw_filter)
            names = DeckService(client).fetch_deck_names()
            text = build_export(names, prefixes)
            count = len(text.splitlines())
            return {
                "decks": text.splitlines(),
                "text": text,
                "count": count,
                "total": len(names),
                "filter": prefixes,
            }
    except AnkiConnectError as exc:
        raise ApiError(str(exc), status=502) from exc

    raise ApiError("Rota não encontrada.", status=404)


class DeckRequestHandler(BaseHTTPRequestHandler):
    """Atende a página e as chamadas da API."""

    server_version = "AIAnkiDeck/1.0"

    def do_GET(self) -> None:  # noqa: N802 - nome exigido pela biblioteca
        path = urlsplit(self.path).path
        if path == "/api/info":
            self._send_json({"default_url": DEFAULT_URL, "default_timeout": DEFAULT_TIMEOUT})
            return
        entry = STATIC_FILES.get(path)
        if entry is None:
            self._send_bytes(404, b"Not found", "text/plain; charset=utf-8")
            return
        filename, content_type = entry
        try:
            data = (WEB_ROOT / filename).read_bytes()
        except OSError:
            self._send_bytes(500, b"Arquivo da interface nao encontrado.", "text/plain; charset=utf-8")
            return
        self._send_bytes(200, data, content_type)

    def do_POST(self) -> None:  # noqa: N802 - nome exigido pela biblioteca
        path = urlsplit(self.path).path
        try:
            payload = self._read_json()
            result = handle_api(path, payload)
        except ApiError as exc:
            self._send_json({"error": exc.message}, exc.status)
            return
        except Exception as exc:  # noqa: BLE001 - nunca deixar a interface sem resposta
            self._send_json({"error": f"Erro inesperado: {exc}"}, 500)
            return
        self._send_json(result)

    def _read_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError("Tamanho da requisição inválido.") from None
        if length > MAX_BODY_BYTES:
            raise ApiError("A requisição é grande demais.", status=413)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError("O corpo da requisição não é um JSON válido.") from None
        if not isinstance(data, dict):
            raise ApiError("O corpo da requisição deve ser um objeto JSON.")
        return data

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8")

    def _send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Cria o servidor HTTP (sem iniciar o loop)."""
    server = ThreadingHTTPServer((host, port), DeckRequestHandler)
    server.daemon_threads = True
    return server
