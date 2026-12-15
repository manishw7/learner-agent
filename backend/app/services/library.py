"""Local knowledge library: parse, chunk, store and index documents.

Files are parsed locally (pypdf, python-docx, python-pptx, stdlib). Nothing is
uploaded anywhere. Embeddings are optional; FTS5 indexing always works.
"""
from __future__ import annotations

import csv
import hashlib
import io
import sqlite3
import uuid
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .. import config
from ..db import now_iso
from . import activity, embeddings, ollama

AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".webm"}
ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".pptx", ".md", ".markdown", ".txt", ".csv", ".html", ".htm",
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".cpp", ".h", ".go", ".rs",
    ".sql", ".json", ".yaml", ".yml", ".toml", ".sh",
} | AUDIO_EXTENSIONS
TEXT_EXTENSIONS = ALLOWED_EXTENSIONS - {".pdf", ".docx", ".pptx"} - AUDIO_EXTENSIONS
EMBED_BATCH_SIZE = 16


class LibraryError(RuntimeError):
    pass


def stored_document_path(value: str) -> Path:
    """Resolve a stored document path.

    New rows store a filename relative to UPLOAD_DIR so a backup can be
    restored anywhere. Legacy absolute paths are still honoured.
    """
    path = Path(value)
    return path if path.is_absolute() else config.UPLOAD_DIR / path


class _HtmlText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in {"script", "style"}:
            self._skip = True
        elif tag in {"p", "br", "div", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)

    def text(self) -> str:
        return "".join(self.parts)


def _blocks_pdf(path: Path) -> list[dict[str, Any]]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    blocks = []
    for index, page in enumerate(reader.pages):
        text = (page.extract_text() or "").strip()
        if text:
            blocks.append({"text": text, "page": index + 1, "section": None})
    return blocks


def _blocks_docx(path: Path) -> list[dict[str, Any]]:
    import docx

    document = docx.Document(str(path))
    blocks: list[dict[str, Any]] = []
    section: str | None = None
    buffer: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style = (paragraph.style.name or "").lower() if paragraph.style else ""
        if style.startswith("heading"):
            if buffer:
                blocks.append({"text": "\n".join(buffer), "page": None, "section": section})
                buffer = []
            section = text
            blocks.append({"text": text, "page": None, "section": section})
        else:
            buffer.append(text)
    if buffer:
        blocks.append({"text": "\n".join(buffer), "page": None, "section": section})
    return blocks


def _blocks_pptx(path: Path) -> list[dict[str, Any]]:
    from pptx import Presentation

    presentation = Presentation(str(path))
    blocks = []
    for index, slide in enumerate(presentation.slides):
        texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                texts.append(shape.text.strip())
        if texts:
            blocks.append({"text": "\n".join(texts), "page": index + 1, "section": None})
    return blocks


def _blocks_markdown(text: str) -> list[dict[str, Any]]:
    blocks = []
    section = None
    buffer: list[str] = []

    def flush() -> None:
        nonlocal buffer
        if buffer:
            blocks.append({"text": "\n".join(buffer), "page": None, "section": section})
            buffer = []

    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            flush()
            section = line.strip("# ").strip()
            blocks.append({"text": line, "page": None, "section": section})
        else:
            buffer.append(line)
    flush()
    return blocks


def _blocks_plain(text: str, ext: str) -> list[dict[str, Any]]:
    if ext in {".md", ".markdown"}:
        return _blocks_markdown(text)
    if ext in {".html", ".htm"}:
        parser = _HtmlText()
        parser.feed(text)
        return [{"text": parser.text(), "page": None, "section": None}]
    if ext == ".csv":
        rows = list(csv.reader(io.StringIO(text)))
        lines = [", ".join(row) for row in rows]
        return [{"text": "\n".join(lines), "page": None, "section": None}]
    return [{"text": text, "page": None, "section": None}]


def parse_blocks(path: Path, ext: str) -> list[dict[str, Any]]:
    try:
        if ext == ".pdf":
            return _blocks_pdf(path)
        if ext == ".docx":
            return _blocks_docx(path)
        if ext == ".pptx":
            return _blocks_pptx(path)
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        return _blocks_plain(text, ext)
    except Exception as exc:  # noqa: BLE001 - surfaced to the user as a document error
        raise LibraryError(f"Could not read {path.name}: {exc}") from exc


def chunk_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    size = config.CHUNK_CHARS
    overlap = config.CHUNK_OVERLAP
    for block in blocks:
        text = (block.get("text") or "").strip()
        if not text:
            continue
        page = block.get("page")
        section = block.get("section")
        start = 0
        while start < len(text):
            end = min(len(text), start + size)
            if end < len(text):
                boundary = text.rfind("\n", start + size // 2, end)
                if boundary > start:
                    end = boundary
            piece = text[start:end].strip()
            if piece:
                chunks.append({
                    "content": piece,
                    "page": page,
                    "section": section,
                    "order_index": len(chunks),
                    "token_estimate": max(1, len(piece) // 4),
                })
            if end >= len(text):
                break
            start = max(start + 1, end - overlap)
    return chunks


def create_document(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    filename: str,
    content: bytes,
    title: str | None = None,
) -> tuple[int, bool]:
    """Store a document. Returns (document_id, duplicate)."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise LibraryError(f"Unsupported file type: {ext or 'unknown'}")
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise LibraryError("File is larger than the 40 MB limit")
    if ext in AUDIO_EXTENSIONS and len(content) > config.MAX_UPLOAD_BYTES:
        raise LibraryError("Audio file is too large")
    digest = hashlib.sha256(content).hexdigest()
    _backfill_hashes(conn, project_id)
    existing = conn.execute(
        "SELECT id FROM documents WHERE project_id = ? AND content_hash = ?", (project_id, digest)
    ).fetchone()
    if existing:
        return int(existing["id"]), True
    config.ensure_dirs()
    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = config.UPLOAD_DIR / stored_name
    stored_path.write_bytes(content)
    cursor = conn.execute(
        "INSERT INTO documents(project_id, title, filename, stored_path, mime, ext, size_bytes, status, "
        "content_hash, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (
            project_id,
            (title or Path(filename).stem).strip() or filename,
            filename,
            stored_name,
            "application/octet-stream",
            ext,
            len(content),
            "pending",
            digest,
            now_iso(),
        ),
    )
    conn.commit()
    return int(cursor.lastrowid), False


def _backfill_hashes(conn: sqlite3.Connection, project_id: int) -> None:
    rows = conn.execute(
        "SELECT id, stored_path FROM documents WHERE project_id = ? AND content_hash IS NULL", (project_id,)
    ).fetchall()
    for row in rows:
        path = stored_document_path(row["stored_path"])
        if path.exists():
            conn.execute(
                "UPDATE documents SET content_hash = ? WHERE id = ?",
                (hashlib.sha256(path.read_bytes()).hexdigest(), row["id"]),
            )
    if rows:
        conn.commit()


def _embed_batch(
    conn: sqlite3.Connection, project_id: int, batch: list[tuple[int, str]]
) -> tuple[int, str | None]:
    """Embed one batch. Returns (stored_count, model). Never raises for Ollama errors."""
    vectors = embeddings.embed_texts(conn, [content for _, content in batch])
    if not vectors:
        return 0, None
    model = ollama.embedding_model(conn)
    for (chunk_id, _), vector in zip(batch, vectors):
        embeddings.store_embedding(conn, "chunk", chunk_id, project_id, vector, model)
    return len(batch), model


def process_document(conn: sqlite3.Connection, document_id: int) -> None:
    """Parse, chunk and embed incrementally, persisting progress as it goes."""
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        return
    if row["ext"] in AUDIO_EXTENSIONS:
        conn.execute("UPDATE documents SET status = 'media', error = NULL WHERE id = ?", (document_id,))
        conn.commit()
        return
    path = stored_document_path(row["stored_path"])
    try:
        conn.execute(
            "UPDATE documents SET status = 'processing', error = NULL, total_chunks = 0, indexed_chunks = 0 WHERE id = ?",
            (document_id,),
        )
        conn.commit()
        if not path.exists():
            raise LibraryError("Stored file is missing")
        blocks = parse_blocks(path, row["ext"])
        if not blocks:
            raise LibraryError("No readable text was found in this file")
        pages = max((block.get("page") or 0 for block in blocks), default=0) or None
        conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
        conn.commit()

        total = 0
        indexed = 0
        pending: list[tuple[int, str]] = []
        embedding_failed = False
        model: str | None = None
        for block in blocks:
            for chunk in chunk_blocks([block]):
                cursor = conn.execute(
                    "INSERT INTO chunks(document_id, project_id, content, page, section, order_index, token_estimate) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (
                        document_id, row["project_id"], chunk["content"], chunk["page"], chunk["section"],
                        chunk["order_index"], chunk["token_estimate"],
                    ),
                )
                total += 1
                pending.append((int(cursor.lastrowid), chunk["content"]))
                if len(pending) >= EMBED_BATCH_SIZE:
                    if not embedding_failed:
                        activity.wait_for_quiet()
                        stored, model = _embed_batch(conn, row["project_id"], pending)
                        indexed += stored
                        if stored == 0:
                            embedding_failed = True
                    pending = []
                    conn.execute(
                        "UPDATE documents SET total_chunks = ?, indexed_chunks = ?, embedding_model = ? WHERE id = ?",
                        (total, indexed, model, document_id),
                    )
                    conn.commit()
        if pending and not embedding_failed:
            activity.wait_for_quiet()
            stored, model = _embed_batch(conn, row["project_id"], pending)
            indexed += stored
            if stored == 0:
                embedding_failed = True
        conn.execute(
            "UPDATE documents SET total_chunks = ?, indexed_chunks = ?, embedding_model = ? WHERE id = ?",
            (total, indexed, model, document_id),
        )

        if total and indexed == total:
            status, error = "ready", None
        elif indexed > 0:
            status = "partial"
            error = f"{indexed} of {total} sections embedded. Retry indexing when the embedding model is available."
        else:
            status = "text_only"
            error = "Embeddings unavailable: keyword search still works. Retry indexing later if you want semantic search."
        conn.execute(
            "UPDATE documents SET status = ?, pages = ?, indexed_at = ?, error = ? WHERE id = ?",
            (status, pages, now_iso(), error, document_id),
        )
        conn.execute(
            "DELETE FROM embeddings WHERE owner_type = 'chunk' AND owner_id NOT IN (SELECT id FROM chunks)"
        )
        conn.commit()
    except Exception as exc:  # noqa: BLE001 - error is stored and shown in the UI
        conn.rollback()
        conn.execute(
            "UPDATE documents SET status = 'error', error = ? WHERE id = ?", (str(exc)[:1000], document_id)
        )
        conn.commit()


def reindex_document(conn: sqlite3.Connection, document_id: int) -> dict[str, Any]:
    """Retry embedding for an already-parsed document without re-reading the file."""
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        raise LibraryError("Document not found")
    chunks = conn.execute(
        "SELECT id, content FROM chunks WHERE document_id = ? ORDER BY order_index", (document_id,)
    ).fetchall()
    if not chunks:
        raise LibraryError("No extracted text to index. Re-upload the document instead.")
    conn.execute(
        "DELETE FROM embeddings WHERE owner_type = 'chunk' AND owner_id IN "
        "(SELECT id FROM chunks WHERE document_id = ?)", (document_id,)
    )
    conn.commit()
    indexed = 0
    model: str | None = None
    failure: str | None = None
    batch: list[tuple[int, str]] = []
    for chunk in chunks:
        batch.append((int(chunk["id"]), chunk["content"]))
        if len(batch) >= EMBED_BATCH_SIZE:
            activity.wait_for_quiet()
            stored, model = _embed_batch(conn, row["project_id"], batch)
            indexed += stored
            batch = []
            conn.execute(
                "UPDATE documents SET indexed_chunks = ?, total_chunks = ?, embedding_model = ? WHERE id = ?",
                (indexed, len(chunks), model, document_id),
            )
            conn.commit()
            if stored == 0:
                failure = "The embedding model is unavailable or failed."
                break
    if batch and not failure:
        stored, model = _embed_batch(conn, row["project_id"], batch)
        indexed += stored
        if stored == 0:
            failure = "The embedding model is unavailable or failed."
    total = len(chunks)
    if indexed == total:
        status, error = "ready", None
    elif indexed:
        status, error = "partial", failure or f"{indexed} of {total} sections embedded."
    else:
        status = "text_only"
        error = failure or "Embeddings unavailable: keyword search still works."
    conn.execute(
        "UPDATE documents SET status = ?, indexed_chunks = ?, total_chunks = ?, embedding_model = ?, error = ? WHERE id = ?",
        (status, indexed, total, model, error, document_id),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    data = dict(updated)
    data.pop("stored_path", None)
    return data


def list_documents(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.document_id = d.id) AS chunk_count, "
        "(SELECT COUNT(*) FROM embeddings e JOIN chunks c ON c.id = e.owner_id "
        " WHERE c.document_id = d.id AND e.owner_type = 'chunk') AS embedded_chunks "
        "FROM documents d WHERE d.project_id = ? ORDER BY d.created_at DESC",
        (project_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item.pop("stored_path", None)
        total = item.get("chunk_count") or 0
        item["progress"] = round((item.get("embedded_chunks") or 0) / total, 3) if total else 0.0
        result.append(item)
    return result


def delete_document(conn: sqlite3.Connection, document_id: int) -> bool:
    row = conn.execute("SELECT stored_path FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        return False
    conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    conn.execute("DELETE FROM embeddings WHERE owner_type = 'chunk' AND owner_id NOT IN (SELECT id FROM chunks)")
    conn.commit()
    try:
        stored_document_path(row["stored_path"]).unlink(missing_ok=True)
    except OSError:
        pass
    return True


def create_note(
    conn: sqlite3.Connection,
    *,
    project_id: int,
    title: str,
    content: str,
    kind: str = "note",
    document_id: int | None = None,
) -> int:
    stamp = now_iso()
    cursor = conn.execute(
        "INSERT INTO notes(project_id, document_id, title, content, kind, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?)",
        (project_id, document_id, title.strip() or "Untitled note", content, kind, stamp, stamp),
    )
    conn.commit()
    return int(cursor.lastrowid)


def list_notes(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM notes WHERE project_id = ? ORDER BY updated_at DESC", (project_id,)
    ).fetchall()
    return [dict(row) for row in rows]


def delete_note(conn: sqlite3.Connection, note_id: int) -> bool:
    cursor = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    conn.commit()
    return cursor.rowcount > 0


__all__ = [
    "ALLOWED_EXTENSIONS",
    "LibraryError",
    "chunk_blocks",
    "create_document",
    "create_note",
    "delete_document",
    "delete_note",
    "list_documents",
    "list_notes",
    "parse_blocks",
    "process_document",
    "reindex_document",
    "stored_document_path",
]
