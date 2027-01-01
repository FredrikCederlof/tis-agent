"""Ingest must not skip or keep a document that has no searchable chunks."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

from tis_agent.config import Settings
from tis_agent.ingest_document import content_hash, ingest_bytes


SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    supabase_secret_key="secret",
    openai_api_key="sk-test",
)


class Result:
    def __init__(self, data: list[dict[str, Any]] | None = None, count: int | None = None):
        self.data = data or []
        self.count = count


class FakeQuery:
    def __init__(self, store: "FakeSupabase", table: str):
        self.store = store
        self.table_name = table
        self._filters: dict[str, Any] = {}
        self._count = False
        self._insert: dict[str, Any] | list[dict[str, Any]] | None = None
        self._delete = False

    def select(self, *_args: Any, **kwargs: Any) -> FakeQuery:
        self._count = kwargs.get("count") == "exact"
        return self

    def insert(self, row: dict[str, Any] | list[dict[str, Any]]) -> FakeQuery:
        self._insert = row
        return self

    def delete(self) -> FakeQuery:
        self._delete = True
        return self

    def eq(self, key: str, value: Any) -> FakeQuery:
        self._filters[key] = value
        return self

    def limit(self, _n: int) -> FakeQuery:
        return self

    def execute(self) -> Result:
        if self.table_name == "documents" and self._insert is not None:
            row = dict(self._insert)  # type: ignore[arg-type]
            row["id"] = "doc-new"
            self.store.documents[row["id"]] = row
            self.store.inserted_documents.append(row)
            return Result([row])
        if self.table_name == "documents" and self._delete:
            doc_id = str(self._filters.get("id") or "")
            self.store.documents.pop(doc_id, None)
            self.store.chunks = [
                chunk for chunk in self.store.chunks if chunk.get("document_id") != doc_id
            ]
            self.store.deleted_documents.append(doc_id)
            return Result([])
        if self.table_name == "documents":
            rows = list(self.store.documents.values())
            drive_id = self._filters.get("drive_file_id")
            title = self._filters.get("title")
            if drive_id:
                rows = [row for row in rows if row.get("drive_file_id") == drive_id]
            elif title:
                rows = [row for row in rows if row.get("title") == title]
            return Result(rows[:1])
        if self.table_name == "chunks" and self._insert is not None:
            if self.store.fail_chunk_insert:
                raise RuntimeError("chunk insert failed")
            rows = self._insert if isinstance(self._insert, list) else [self._insert]
            self.store.chunks.extend(rows)
            return Result(rows)
        if self.table_name == "chunks":
            doc_id = self._filters.get("document_id")
            rows = [
                chunk
                for chunk in self.store.chunks
                if not doc_id or chunk.get("document_id") == doc_id
            ]
            return Result(rows, count=len(rows) if self._count else None)
        return Result([])


class FakeSupabase:
    def __init__(self) -> None:
        self.documents: dict[str, dict[str, Any]] = {}
        self.chunks: list[dict[str, Any]] = []
        self.inserted_documents: list[dict[str, Any]] = []
        self.deleted_documents: list[str] = []
        self.fail_chunk_insert = False

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self, name)


def _ingest(store: FakeSupabase, payload: bytes) -> Any:
    with (
        patch("tis_agent.ingest_document.make_supabase", return_value=store),
        patch("tis_agent.ingest_document.make_openai", return_value=object()),
        patch(
            "tis_agent.ingest_document.embed_texts",
            side_effect=lambda _client, _model, texts: [[0.1, 0.2] for _ in texts],
        ),
    ):
        return ingest_bytes(
            SETTINGS,
            data=payload,
            title="Community Handbook",
            mime_type="text/plain",
            storage_path="sources/handbook.txt",
            drive_file_id="drive-handbook",
            source_type="handbook",
        )


def test_ingest_skips_unchanged_document_that_already_has_chunks() -> None:
    payload = b"Absence must be reported by 8am."
    store = FakeSupabase()
    store.documents["doc-existing"] = {
        "id": "doc-existing",
        "title": "Community Handbook",
        "drive_file_id": "drive-handbook",
        "content_hash": content_hash(payload),
        "storage_path": "sources/handbook.txt",
    }
    store.chunks.append({"id": "chunk-1", "document_id": "doc-existing"})

    result = _ingest(store, payload)

    assert result.skipped is True
    assert result.document_id == "doc-existing"
    assert store.inserted_documents == []
    assert store.deleted_documents == []


def test_ingest_rebuilds_unchanged_document_with_no_chunks() -> None:
    payload = b"Absence must be reported by 8am."
    store = FakeSupabase()
    store.documents["doc-empty"] = {
        "id": "doc-empty",
        "title": "Community Handbook",
        "drive_file_id": "drive-handbook",
        "content_hash": content_hash(payload),
        "storage_path": "sources/handbook.txt",
    }

    result = _ingest(store, payload)

    assert result.skipped is False
    assert result.chunks >= 1
    assert "doc-empty" in store.deleted_documents
    assert store.documents["doc-new"]["content_hash"] == content_hash(payload)
    assert any(chunk.get("document_id") == "doc-new" for chunk in store.chunks)


def test_failed_chunk_insert_deletes_incomplete_document() -> None:
    payload = b"Absence must be reported by 8am."
    store = FakeSupabase()
    store.fail_chunk_insert = True

    try:
        _ingest(store, payload)
        raise AssertionError("ingest should fail when chunks cannot be stored")
    except RuntimeError as exc:
        assert "chunk insert failed" in str(exc)

    assert store.inserted_documents
    assert "doc-new" in store.deleted_documents
    assert store.documents == {}
    assert store.chunks == []
