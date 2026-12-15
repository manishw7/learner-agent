"""Local knowledge library: parse, chunk, store and index documents.

Files are parsed locally (pypdf, python-docx, python-pptx, stdlib). Nothing is
uploaded anywhere. Embeddings are optional; FTS5 indexing always works.
"""
from __future__ import annotations

import csv
import io
import sqlite3
import uuid
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .. import config
from ..db import json_dumps, now_iso
from . import embeddings

ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".pptx", ".md", ".markdown", ".txt", ".csv", ".html", ".htm",
    ".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".c", ".cpp", ".h", ".go", ".rs",
    ".sql", ".json", ".yaml", ".yml", ".toml", ".sh",
}
TEXT_EXTENSIONS = ALLOWED_EXTENSIONS - {".pdf", ".docx", ".pptx"}
MAX_CHUNKS_FOR_EMBEDDING = 400


class LibraryError(RuntimeError):
    pass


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
) -> int:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise LibraryError(f"Unsupported file type: {ext or 'unknown'}")
    if len(content) > config.MAX_UPLOAD_BYTES:
        raise LibraryError("File is larger than the 40 MB limit")
    config.ensure_dirs()
    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = config.UPLOAD_DIR / stored_name
    stored_path.write_bytes(content)
    cursor = conn.execute(
        "INSERT INTO documents(project_id, title, filename, stored_path, mime, ext, size_bytes, status, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (
            project_id,
            (title or Path(filename).stem).strip() or filename,
            filename,
            str(stored_path),
            "application/octet-stream",
            ext,
            len(content),
            "pending",
            now_iso(),
        ),
    )
    conn.commit()
    return int(cursor.lastrowid)


def process_document(conn: sqlite3.Connection, document_id: int) -> None:
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        return
    path = Path(row["stored_path"])
    ext = row["ext"]
    try:
        conn.execute("UPDATE documents SET status = 'processing' WHERE id = ?", (document_id,))
        conn.commit()
        if not path.exists():
            raise LibraryError("Stored file is missing")
        blocks = parse_blocks(path, ext)
        if not blocks:
            raise LibraryError("No readable text was found in this file")
        chunks = chunk_blocks(blocks)
        if not chunks:
            raise LibraryError("No readable text was found in this file")
        pages = max((b.get("page") or 0 for b in blocks), default=0) or None
        conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
        for chunk in chunks:
            cursor = conn.execute(
                "INSERT INTO chunks(document_id, project_id, content, page, section, order_index, token_estimate) "
                "VALUES(?,?,?,?,?,?,?)",
                (
                    document_id,
                    row["project_id"],
                    chunk["content"],
                    chunk["page"],
                    chunk["section"],
                    chunk["order_index"],
                    chunk["token_estimate"],
                ),
            )
            chunk_id = int(cursor.lastrowid)
            chunk["id"] = chunk_id
        conn.commit()

        # Embeddings are a best-effort enhancement, batched to stay memory-friendly.
        indexed = 0
        batch_size = 16
        for start in range(0, min(len(chunks), MAX_CHUNKS_FOR_EMBEDDING), batch_size):
            batch = chunks[start : start + batch_size]
            vectors = embeddings.embed_texts(conn, [item["content"] for item in batch])
            if not vectors:
                break
            from . import ollama

            model = ollama.embedding_model(conn)
            for item, vector in zip(batch, vectors):
                embeddings.store_embedding(conn, "chunk", item["id"], row["project_id"], vector, model)
            indexed += len(batch)
            conn.commit()

        status = "ready" if indexed else "text_only"
        conn.execute(
            "UPDATE documents SET status = ?, pages = ?, indexed_at = ?, error = NULL WHERE id = ?",
            (status, pages, now_iso(), document_id),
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


def list_documents(conn: sqlite3.Connection, project_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.document_id = d.id) AS chunk_count "
        "FROM documents d WHERE d.project_id = ? ORDER BY d.created_at DESC",
        (project_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item.pop("stored_path", None)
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
        Path(row["stored_path"]).unlink(missing_ok=True)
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
]
