"""Cliente HTTP do AnkiConnect (API versão 6).

Toda requisição é um POST JSON ``{"action", "version", "params"}`` e toda
resposta é um JSON com os campos ``result`` e ``error``.

O cliente só executa as ações usadas por este programa: ``version``,
``deckNames`` e ``createDeck``. Nenhuma ação apaga, renomeia ou move decks.
"""

from __future__ import annotations

import http.client
import json
import os
import socket
import urllib.error
import urllib.request
from typing import Any, Callable
from urllib.parse import urlsplit

DEFAULT_URL = os.environ.get("ANKICONNECT_URL", "http://127.0.0.1:8765")
API_VERSION = 6
DEFAULT_TIMEOUT = 5.0
MAX_TIMEOUT = 300.0

# Lista branca de ações permitidas.
ALLOWED_ACTIONS = frozenset({"version", "deckNames", "createDeck"})


class AnkiConnectError(Exception):
    """Erro base para qualquer falha na comunicação com o AnkiConnect."""


class AnkiConnectionError(AnkiConnectError):
    """Não foi possível conectar (Anki fechado, AnkiConnect ausente, URL errada)."""


class AnkiTimeoutError(AnkiConnectError):
    """O AnkiConnect não respondeu dentro do tempo limite."""


class AnkiResponseError(AnkiConnectError):
    """Resposta HTTP/JSON inválida ou em formato inesperado."""


class AnkiApiError(AnkiConnectError):
    """O AnkiConnect respondeu com um erro (campo ``error`` não nulo)."""


def normalize_url(url: str) -> str:
    """Valida e normaliza o endereço do AnkiConnect.

    Acrescenta ``http://`` quando o esquema for omitido.

    Raises:
        AnkiConnectError: se o endereço for vazio ou inválido.
    """
    cleaned = (url or "").strip()
    if not cleaned:
        raise AnkiConnectError("Informe o endereço do AnkiConnect.")
    if "://" not in cleaned:
        cleaned = "http://" + cleaned
    parts = urlsplit(cleaned)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise AnkiConnectError(f"Endereço inválido: '{url}'. Exemplo: {DEFAULT_URL}")
    return cleaned


def parse_timeout(value: object) -> float:
    """Converte o timeout recebido (número ou texto) em segundos.

    Raises:
        AnkiConnectError: se não for numérico ou estiver fora da faixa.
    """
    if isinstance(value, bool) or value is None:
        raise AnkiConnectError("O timeout deve ser um número (em segundos).")
    try:
        timeout = float(str(value).strip().replace(",", "."))
    except ValueError:
        raise AnkiConnectError("O timeout deve ser um número (em segundos).") from None
    if not 0 < timeout <= MAX_TIMEOUT:
        raise AnkiConnectError(
            f"O timeout deve estar entre 0 e {MAX_TIMEOUT:g} segundos."
        )
    return timeout


class AnkiClient:
    """Cliente mínimo do AnkiConnect."""

    def __init__(
        self,
        url: str = DEFAULT_URL,
        timeout: float = DEFAULT_TIMEOUT,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        """Cria o cliente.

        Args:
            url: endereço do AnkiConnect.
            timeout: tempo limite, em segundos, de cada requisição.
            opener: substituto de ``urllib.request.urlopen`` (usado em testes).
        """
        if timeout <= 0:
            raise AnkiConnectError("O timeout deve ser maior que zero.")
        self.url = normalize_url(url)
        self.timeout = timeout
        self._opener = opener or urllib.request.urlopen

    def invoke(self, action: str, **params: Any) -> Any:
        """Executa uma ação permitida e devolve o campo ``result``.

        Raises:
            AnkiConnectError: (ou subclasse) em qualquer falha.
        """
        if action not in ALLOWED_ACTIONS:
            raise AnkiConnectError(f"Ação '{action}' não é permitida por este programa.")
        payload = json.dumps(
            {"action": action, "version": API_VERSION, "params": params},
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with self._opener(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise AnkiResponseError(
                f"O servidor respondeu com erro HTTP {exc.code}. "
                "Verifique se o endereço pertence ao AnkiConnect."
            ) from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (socket.timeout, TimeoutError)):
                raise self._timeout_error() from exc
            raise self._connection_error(exc.reason) from exc
        except (socket.timeout, TimeoutError) as exc:
            raise self._timeout_error() from exc
        except http.client.HTTPException as exc:
            raise AnkiResponseError(f"Resposta HTTP inválida: {exc}") from exc
        except OSError as exc:
            raise self._connection_error(exc) from exc

        return self._parse(raw)

    def get_version(self) -> int:
        """Retorna a versão da API informada pelo AnkiConnect."""
        version = self.invoke("version")
        if not isinstance(version, int) or isinstance(version, bool):
            raise AnkiResponseError(
                f"Versão do AnkiConnect em formato inesperado: {version!r}."
            )
        return version

    def check_connection(self) -> int:
        """Verifica a conectividade e retorna a versão da API.

        Raises:
            AnkiConnectError: se não conectar ou se a versão for antiga demais.
        """
        version = self.get_version()
        if version < API_VERSION:
            raise AnkiConnectError(
                f"O AnkiConnect instalado usa a API versão {version}, "
                f"mas é necessária a versão {API_VERSION} ou superior. "
                "Atualize o add-on."
            )
        return version

    def get_deck_names(self) -> Any:
        """Chama ``deckNames`` e devolve o resultado bruto (validado no serviço)."""
        return self.invoke("deckNames")

    def create_deck(self, name: str) -> Any:
        """Chama ``createDeck`` para um nome de deck."""
        return self.invoke("createDeck", deck=name)

    # ------------------------------------------------------------------ helpers
    def _timeout_error(self) -> AnkiTimeoutError:
        return AnkiTimeoutError(
            f"Tempo esgotado ({self.timeout:g} s) aguardando o AnkiConnect. "
            "O Anki pode estar ocupado (sincronizando ou com um diálogo aberto)."
        )

    def _connection_error(self, reason: object) -> AnkiConnectionError:
        return AnkiConnectionError(
            f"Não foi possível conectar ao AnkiConnect em {self.url} ({reason}). "
            "Verifique se o Anki está aberto, se o add-on AnkiConnect está "
            "instalado e se o endereço está correto."
        )

    @staticmethod
    def _parse(raw: bytes) -> Any:
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AnkiResponseError(
                "A resposta não é um JSON válido. Verifique se o endereço "
                "pertence ao AnkiConnect."
            ) from exc
        if not isinstance(data, dict):
            raise AnkiResponseError("A resposta do AnkiConnect não é um objeto JSON.")
        if "error" not in data:
            raise AnkiResponseError("A resposta não contém o campo 'error'.")
        if "result" not in data:
            raise AnkiResponseError("A resposta não contém o campo 'result'.")
        if data["error"] is not None:
            raise AnkiApiError(f"Erro retornado pelo AnkiConnect: {data['error']}")
        return data["result"]
