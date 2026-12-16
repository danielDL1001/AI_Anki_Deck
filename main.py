"""AI Anki Deck — importação e exportação de decks do Anki.

Uso:
    python main.py                 # abre a interface no navegador
    python main.py --no-browser    # só inicia o servidor
    python main.py --host 0.0.0.0  # libera o acesso na rede local (Android)
    python main.py --port 8000     # porta do servidor
"""

from __future__ import annotations

import argparse
import socket
import sys
import threading
import webbrowser

from server import create_server

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Lê os argumentos de linha de comando."""
    parser = argparse.ArgumentParser(description="AI Anki Deck")
    parser.add_argument("--host", default=DEFAULT_HOST, help="endereço do servidor")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="porta do servidor")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="não abre o navegador automaticamente",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Inicia o servidor local e mostra a interface."""
    args = parse_args(argv)
    try:
        server = create_server(args.host, args.port)
    except OSError as exc:
        print(f"Nao foi possivel iniciar o servidor em {args.host}:{args.port} ({exc}).", file=sys.stderr)
        return 1

    url = f"http://{'127.0.0.1' if args.host in ('0.0.0.0', '::') else args.host}:{args.port}/"
    print("=" * 46)
    print("  AI Anki Deck")
    print("=" * 46)
    print(f"Interface: {url}")
    if args.host in ("0.0.0.0", "::"):
        print(f"Na rede local: http://{_local_ip()}:{args.port}/")
        print("Use esse endereco no navegador do celular.")
    print("Feche esta janela para encerrar.\n")

    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando...")
    finally:
        server.server_close()
    return 0


def _local_ip() -> str:
    """Descobre o IP local usado na rede (sem enviar dados)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            return probe.getsockname()[0]
    except OSError:
        return "SEU-IP"


if __name__ == "__main__":
    sys.exit(main())
