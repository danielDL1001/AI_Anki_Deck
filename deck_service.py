"""Leitura da entrada, criação de decks e seleção para exportação.

A importação lê linhas no formato ``Deck::Subdeck::Folha`` e garante que
todos os decks (e seus pais) existam no Anki.

A exportação lê os nomes de todos os decks, filtra por prefixo
(por exemplo ``Python``) e devolve o texto pronto para copiar ou baixar.
"""

from __future__ import annotations

from typing import Any, Callable

from anki_client import AnkiClient, AnkiResponseError

SEPARATOR = "::"


class ExportError(Exception):
    """Falha ao montar a lista para exportação."""


# --------------------------------------------------------------------- entrada
def parse_input(text: str) -> tuple[list[str], list[str]]:
    """Lê o texto digitado e devolve (decks válidos, avisos).

    Regras:
        - espaços no início/fim da linha e de cada nível são removidos;
        - linhas vazias são ignoradas em silêncio;
        - duplicatas exatas são ignoradas;
        - ``A::::B``, ``::A`` e ``A::`` geram aviso e são ignoradas.
    """
    valid: list[str] = []
    seen: set[str] = set()
    warnings: list[str] = []

    for number, raw_line in enumerate((text or "").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        segments = [segment.strip() for segment in line.split(SEPARATOR)]
        if any(segment == "" for segment in segments):
            warnings.append(
                f"Linha {number} ignorada (sintaxe inválida): \"{line}\""
            )
            continue
        name = SEPARATOR.join(segments)
        if name in seen:
            continue
        seen.add(name)
        valid.append(name)

    return valid, warnings


def expand_with_ancestors(names: list[str]) -> set[str]:
    """Inclui todos os decks pai implícitos (``A::B::C`` → ``A``, ``A::B``, ``A::B::C``)."""
    full: set[str] = set()
    for name in names:
        segments = name.split(SEPARATOR)
        for level in range(1, len(segments) + 1):
            full.add(SEPARATOR.join(segments[:level]))
    return full


def _sort_key(name: str) -> tuple[tuple[str, str], ...]:
    # Compara nível a nível: o pai vem antes dos filhos e cada grupo fica junto.
    return tuple((part.casefold(), part) for part in name.split(SEPARATOR))


def sort_deck_names(names: list[str]) -> list[str]:
    """Ordena os caminhos de forma determinística e hierárquica."""
    return sorted(names, key=_sort_key)


def validate_deck_names(raw: object) -> list[str]:
    """Valida a resposta de ``deckNames``.

    Raises:
        AnkiResponseError: se não for uma lista de strings não vazias.
    """
    if not isinstance(raw, list):
        raise AnkiResponseError(
            f"Formato inesperado para a lista de decks: {type(raw).__name__}."
        )
    for item in raw:
        if not isinstance(item, str) or item == "":
            raise AnkiResponseError(f"A lista de decks contém um item inválido: {item!r}.")
    return list(raw)


def remove_duplicates(names: list[str]) -> list[str]:
    """Remove entradas idênticas, preservando a primeira ocorrência e os nomes."""
    return list(dict.fromkeys(names))


def format_deck_list(names: list[str]) -> str:
    """Texto final: uma entrada por linha, sem cabeçalho."""
    return "".join(f"{name}\n" for name in names)


# ----------------------------------------------------------------- exportação
def parse_filter(text: str) -> list[str]:
    """Lê o filtro digitado (um prefixo por linha) e normaliza cada prefixo."""
    prefixes: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        segments = [segment.strip() for segment in line.split(SEPARATOR)]
        if any(segment == "" for segment in segments):
            continue
        prefix = SEPARATOR.join(segments)
        if prefix not in prefixes:
            prefixes.append(prefix)
    return prefixes


def filter_deck_names(names: list[str], prefixes: list[str]) -> list[str]:
    """Mantém os decks cujo nome é o prefixo ou está dentro dele.

    ``Python`` seleciona ``Python``, ``Python::Subdeck`` e
    ``Python::Subdeck::Folha``, mas não ``Python 2``.
    """
    if not prefixes:
        return sort_deck_names(remove_duplicates(names))
    selected = [
        name
        for name in remove_duplicates(names)
        if any(name == prefix or name.startswith(prefix + SEPARATOR) for prefix in prefixes)
    ]
    return sort_deck_names(selected)


def build_export(names: list[str], prefixes: list[str]) -> str:
    """Texto da exportação. Lista vazia gera texto vazio."""
    return format_deck_list(filter_deck_names(names, prefixes))


# -------------------------------------------------------------------- serviços
LogFn = Callable[[str], None]


class DeckService:
    """Operações de deck sobre um ``AnkiClient``."""

    def __init__(self, client: AnkiClient) -> None:
        """Cria o serviço sobre um cliente do AnkiConnect."""
        self._client = client

    def fetch_deck_names(self) -> list[str]:
        """Consulta e devolve todos os decks, ordenados hierarquicamente.

        Raises:
            AnkiConnectError: em falhas de conexão, timeout ou resposta inválida.
        """
        self._client.check_connection()
        return sort_deck_names(remove_duplicates(validate_deck_names(self._client.get_deck_names())))

    def ensure_decks(self, text: str, log: LogFn | None = None) -> dict[str, Any]:
        """Cria os decks da entrada e os pais que faltarem.

        Devolve um resumo com informados, processados, criados, existentes e erros.
        Uma falha em um deck não interrompe os demais.

        Raises:
            AnkiConnectError: se não for possível consultar os decks existentes.
        """
        emit = log or (lambda _message: None)
        summary: dict[str, Any] = {
            "informados": 0,
            "processados": 0,
            "criados": 0,
            "existentes": 0,
            "erros": 0,
            "avisos": [],
        }

        user_decks, warnings = parse_input(text)
        summary["informados"] = len(user_decks)
        summary["avisos"] = warnings
        for warning in warnings:
            emit(f"[AVISO] {warning}")

        if not user_decks:
            emit("[ERRO] Nenhum deck válido foi encontrado na entrada.")
            summary["erros"] += 1
            return summary

        emit(f"{len(user_decks)} deck(s) válido(s) na entrada.")
        ordered = sorted(expand_with_ancestors(user_decks), key=_sort_key)
        emit(f"Total de decks a garantir (incluindo pais): {len(ordered)}")
        emit("Consultando decks já existentes no Anki…")

        self._client.check_connection()
        existing = set(validate_deck_names(self._client.get_deck_names()))
        emit("Criando os decks (pais antes dos filhos)…\n")

        for name in ordered:
            summary["processados"] += 1
            if name in existing:
                summary["existentes"] += 1
                emit(f"[JÁ EXISTIA]  {name}")
                continue
            try:
                self._client.create_deck(name)
            except Exception as exc:  # noqa: BLE001 - registra e continua
                summary["erros"] += 1
                emit(f"[ERRO]  {name} -> {exc}")
                continue
            existing.add(name)
            summary["criados"] += 1
            emit(f"[CRIADO]  {name}")

        emit(
            "\n----- RESUMO FINAL -----\n"
            f"Informados: {summary['informados']} | "
            f"Processados: {summary['processados']} | "
            f"Criados: {summary['criados']} | "
            f"Já existentes: {summary['existentes']} | "
            f"Erros: {summary['erros']}"
        )
        return summary
