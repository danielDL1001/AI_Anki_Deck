import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

from anki_client import (
    AnkiApiError,
    AnkiClient,
    AnkiConnectionError,
    AnkiConnectError,
    AnkiResponseError,
    AnkiTimeoutError,
    parse_timeout,
)
from deck_service import (
    DeckService,
    build_export,
    expand_with_ancestors,
    filter_deck_names,
    format_deck_list,
    parse_filter,
    parse_input,
    remove_duplicates,
    sort_deck_names,
    validate_deck_names,
)


class FakeResponse:
    def __init__(self, body: bytes):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def client_for(decks, version=6, error=None, exc=None, created=None):
    def opener(request, timeout=None):
        if exc is not None:
            raise exc
        action = json.loads(request.data.decode("utf-8"))["action"]
        if action == "version":
            result = version
        elif action == "createDeck":
            result = None
            if created is not None:
                created.append(json.loads(request.data.decode("utf-8"))["params"]["deck"])
        else:
            result = decks
        return FakeResponse(json.dumps({"result": result, "error": error}).encode())

    return AnkiClient(opener=opener)


class InputTests(unittest.TestCase):
    def test_parse_trims_and_skips_blank_and_duplicate_lines(self):
        decks, warnings = parse_input("  A :: B \n\nA::B\nC\n")
        self.assertEqual(decks, ["A::B", "C"])
        self.assertEqual(warnings, [])

    def test_parse_reports_invalid_hierarchy(self):
        decks, warnings = parse_input("A::::B\n::X\nY::\nZ")
        self.assertEqual(decks, ["Z"])
        self.assertEqual(len(warnings), 3)

    def test_ancestors_are_expanded(self):
        self.assertEqual(
            expand_with_ancestors(["A::B::C"]),
            {"A", "A::B", "A::B::C"},
        )

    def test_export_filter_selects_prefix_and_subdecks(self):
        names = ["Python", "Python::Subdeck", "Python::Subdeck::Folha", "Python 2", "Rust"]
        self.assertEqual(
            filter_deck_names(names, ["Python"]),
            ["Python", "Python::Subdeck", "Python::Subdeck::Folha"],
        )

    def test_export_without_filter_returns_all_sorted(self):
        self.assertEqual(
            filter_deck_names(["B", "A::C", "A"], []),
            ["A", "A::C", "B"],
        )

    def test_export_preserves_hierarchy_and_text_format(self):
        text = build_export(["Python::B", "Python", "Python::A::X"], ["Python"])
        self.assertEqual(text, "Python\nPython::A::X\nPython::B\n")
        self.assertEqual(format_deck_list(["A::B"]), "A::B\n")

    def test_parse_filter_drops_empty_entries(self):
        self.assertEqual(parse_filter(" Python \n\nRust::::X\n"), ["Python"])

    def test_filter_does_not_match_similar_names(self):
        self.assertEqual(filter_deck_names(["Pythonista", "Python::A"], ["Python"]), ["Python::A"])


class ImportTests(unittest.TestCase):
    def test_creates_missing_decks_and_parents(self):
        created = []
        service = DeckService(client_for(["Existente"], created=created))
        summary = service.ensure_decks("Existente\nNovo::Filho")
        self.assertEqual(summary["criados"], 2)
        self.assertEqual(summary["existentes"], 1)
        self.assertEqual(created, ["Novo", "Novo::Filho"])

    def test_second_run_does_not_recreate(self):
        client = client_for(["A", "A::B"])
        summary = DeckService(client).ensure_decks("A::B")
        self.assertEqual(summary["criados"], 0)
        self.assertEqual(summary["existentes"], 2)

    def test_empty_input_reports_error(self):
        summary = DeckService(client_for([])).ensure_decks("   \n")
        self.assertEqual(summary["erros"], 1)
        self.assertEqual(summary["criados"], 0)

    def test_connection_failure_is_raised(self):
        service = DeckService(client_for([], exc=urllib.error.URLError(ConnectionRefusedError())))
        with self.assertRaises(AnkiConnectionError):
            service.ensure_decks("A")

    def test_create_failure_continues(self):
        def opener(request, timeout=None):
            action = json.loads(request.data.decode("utf-8"))["action"]
            if action == "createDeck":
                return FakeResponse(json.dumps({"result": None, "error": "falhou"}).encode())
            result = 6 if action == "version" else []
            return FakeResponse(json.dumps({"result": result, "error": None}).encode())

        summary = DeckService(AnkiClient(opener=opener)).ensure_decks("A::B")
        self.assertEqual(summary["erros"], 2)
        self.assertEqual(summary["processados"], 2)


class ExportTests(unittest.TestCase):
    def test_fetch_returns_sorted_unique_names(self):
        service = DeckService(client_for(["B", "A::C", "A", "A"]))
        self.assertEqual(service.fetch_deck_names(), ["A", "A::C", "B"])

    def test_invalid_payload_is_not_empty_success(self):
        for bad in (None, "Python", {"a": 1}, ["ok", 3], ["ok", ""]):
            with self.assertRaises(AnkiResponseError):
                validate_deck_names(bad)

    def test_timeout_and_api_error(self):
        with self.assertRaises(AnkiTimeoutError):
            DeckService(client_for([], exc=TimeoutError())).fetch_deck_names()
        with self.assertRaises(AnkiApiError):
            DeckService(client_for(None, error="boom")).fetch_deck_names()

    def test_sort_is_deterministic(self):
        names = ["b", "A::z", "a", "A::y", "B"]
        self.assertEqual(sort_deck_names(names), sort_deck_names(list(reversed(names))))
        self.assertEqual(remove_duplicates(["A", "A::B", "A", "a"]), ["A", "A::B", "a"])

    def test_unused_actions_are_blocked(self):
        with self.assertRaises(AnkiConnectError):
            client_for([]).invoke("deleteDecks", decks=["A"])

    def test_timeout_parsing(self):
        self.assertEqual(parse_timeout("5,5"), 5.5)
        with self.assertRaises(AnkiConnectError):
            parse_timeout("zero")
        with self.assertRaises(AnkiConnectError):
            parse_timeout(0)


class ServerTests(unittest.TestCase):
    def test_import_endpoint_returns_logs_and_summary(self):
        import server

        created = []
        with mock.patch.object(server, "AnkiClient", lambda url, timeout: client_for([], created=created)):
            result = server.handle_api("/api/import", {"url": "127.0.0.1:8765", "timeout": 5, "text": "Novo::Filho"})
        self.assertEqual(result["summary"]["criados"], 2)
        self.assertEqual(created, ["Novo", "Novo::Filho"])
        self.assertIn("[CRIADO]  Novo::Filho", result["logs"])

    def test_export_endpoint_filters(self):
        import server

        names = ["Python", "Python::Sub", "Rust"]
        with mock.patch.object(server, "AnkiClient", lambda url, timeout: client_for(names)):
            result = server.handle_api("/api/export", {"url": "127.0.0.1:8765", "timeout": 5, "filter": "Python"})
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["text"], "Python\nPython::Sub\n")

    def test_import_endpoint_rejects_empty_text(self):
        import server

        with self.assertRaises(server.ApiError):
            server.handle_api("/api/import", {"url": "127.0.0.1:8765", "timeout": 5, "text": "  "})

    def test_import_endpoint_reports_connection_error(self):
        import server

        failing = client_for([], exc=urllib.error.URLError(ConnectionRefusedError()))
        with mock.patch.object(server, "AnkiClient", lambda url, timeout: failing):
            with self.assertRaises(server.ApiError) as ctx:
                server.handle_api("/api/import", {"url": "127.0.0.1:8765", "timeout": 5, "text": "A"})
        self.assertEqual(ctx.exception.status, 502)


if __name__ == "__main__":
    unittest.main()
