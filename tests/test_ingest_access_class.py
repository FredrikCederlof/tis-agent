"""Re-ingest must keep the access class an admin set on the live document."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

from tis_agent.config import Settings
from tis_agent.ingest_document import ingest_bytes

SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    supabase_secret_key="secret",
    openai_api_key="sk-test",
)


class _Result:
    def __init__(self, data: list[dict[str, Any]]) -> None:
        self.data = data


class _Store:
    def __init__(self) -> None:
        self.inserted: dict[str, Any] | None = None

    def table(self, name: str) -> _Query:
        return _Query(self, name)


class _Query:
    def __init__(self, store: _Store, table: str) -> None:
        self.store = store
        self.table = table
        self.op = "select"
        self.payload: Any = None

    def select(self, *_args: Any) -> _Query:
        self.op = "select"
        return self

    def insert(self, payload: Any) -> _Query:
        self.op = "insert"
        self.payload = payload
        return self

    def delete(self) -> _Query:
        self.op = "delete"
        return self

    def eq(self, *_args: Any) -> _Query:
        return self

    def limit(self, _n: int) -> _Query:
        return self

    def execute(self) -> _Result:
        if self.table == "documents" and self.op == "select":
            return _Result(
                [
                    {
                        "id": "doc-asthma",
                        "content_hash": "old-hash",
                        "storage_path": "sources/asthma.pdf",
                        "access_class": "restricted",
                    }
                ]
            )
        if self.table == "documents" and self.op == "insert":
            stored = dict(self.payload)
            stored["id"] = "doc-new"
            self.store.inserted = stored
            return _Result([stored])
        return _Result([])


def test_reingest_keeps_restricted_access_class() -> None:
    store = _Store()
    with (
        patch("tis_agent.ingest_document.make_supabase", return_value=store),
        patch("tis_agent.ingest_document.make_openai", return_value=object()),
        patch(
            "tis_agent.ingest_document.embed_texts",
            side_effect=lambda _client, _model, texts: [[0.1] for _ in texts],
        ),
    ):
        result = ingest_bytes(
            SETTINGS,
            data=b"Updated asthma action plan for the school clinic.",
            title="Asthma Action Plan - Linked to Toddle",
            mime_type="text/plain",
            storage_path="sources/asthma.txt",
            drive_file_id="drive-asthma",
            source_type="document",
        )

    assert result.skipped is False
    assert store.inserted is not None
    assert store.inserted["access_class"] == "restricted"
