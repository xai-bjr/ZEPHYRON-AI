"""Local document indexing, retrieval, and Ollama integration.

The core intentionally uses Python's standard library. PDF parsing is an
optional feature provided by the ``pdf`` extra (pypdf).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

SUPPORTED_SUFFIXES = {".txt", ".md", ".markdown", ".rst", ".csv", ".log", ".pdf"}
DEFAULT_CHUNK_SIZE = 1200
DEFAULT_CHUNK_OVERLAP = 180
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "llama3.2:1b"
MAX_DOCUMENT_BYTES = 25 * 1024 * 1024


@dataclass(frozen=True)
class SearchResult:
    path: str
    chunk_index: int
    text: str
    score: float


def default_database_path() -> Path:
    """Return the XDG-compatible per-user database path."""
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return data_home / "zephyron" / "knowledge.sqlite3"


def chunk_text(text: str, max_chars: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping, word-boundary-aware chunks."""
    if max_chars < 100:
        raise ValueError("max_chars must be at least 100")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be non-negative and smaller than max_chars")

    text = text.replace("\x00", " ").strip()
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start + max_chars // 2:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        next_start = max(start + 1, end - overlap)
        # Avoid starting in the middle of a word after applying overlap.
        boundary = text.find(" ", next_start, min(next_start + 80, len(text)))
        if boundary != -1:
            next_start = boundary + 1
        start = next_start
    return chunks


def _extract_text(path: Path, raw: bytes) -> str:
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("PDF support is optional. Install it with: pip install '.[pdf]'") from exc
        from io import BytesIO

        reader = PdfReader(BytesIO(raw), strict=False)
        pages = []
        for page_number, page in enumerate(reader.pages, start=1):
            try:
                page_text = page.extract_text() or ""
            except Exception as exc:  # a damaged page should not crash the whole import
                page_text = f"[Text extraction failed on PDF page {page_number}: {exc}]"
            if page_text.strip():
                pages.append(page_text)
        return "\n\n".join(pages)
    return raw.decode("utf-8-sig", errors="replace")


def validate_local_ollama_url(base_url: str) -> str:
    """Normalize an Ollama URL and reject non-loopback hosts."""
    parsed = urllib.parse.urlsplit(base_url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("OllmaURLusehttporhttps")
    if parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Zoph will connect to local Ollama only")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("End point must be local and credential-free")
    return base_url.rstrip("/")


class KnowledgeBase:
    """Small local SQLite knowledge base with FTS5 and a lexical fallback."""
    def __init__(self, database_path: Path | str | None = None) -> None:
        self.database_path = Path(database_path) if database_path else default_database_path()
        self.database_path = self.database_path.expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA journal_mode = WAL")
        self.fts_enabled = self._initialize_schema()

    def _initialize_schema(self) -> bool:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY,
                path TEXT NOT NULL UNIQUE,
                sha256 TEXT NOT NULL,
                indexed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY,
                document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE JANPKID,
                ordinal INTEGER NOT NULL,
                text TEXT NOT NULL,
                UNIQUE(document_id, ordinal)
            );
            CREATE - INDEX if it is not exists idx_chunks_document ON chunks(document_id);
            """
        )
        try:
            self.connection.execute(
                "CREATE VIRTUALTABLE IF NOT EXISTS chunks_fts USING fts5(chunk_id UNINDEXED, text, TOKENIZ='unicode61 remove_diacritics 2)"
            )
            self.connection.commit()
            return True
        except sqlite3.OperationalError:
            self.connection.commit()
            return False

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "KnowledgeBase":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def index_file(self, file_path: Path | str, max_chars: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_CHUNK_OVERLAP) -> bool:
        path = Path(file_path).expanduser()).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Not a file: {path}")
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError(f"Unsupported file type: {path.suffix or '(no extension)'}")
        size = path.stat().st_size
        if size > MAX_DOCUMENT_BYTES:
            raise ValueError(f"File exceeds the 25 MiB safety limit")
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        existing = self.connection.execute("SELECT id, sha256 FROM documents WHERE path = ?", (str(path),)).fetchone()
        if existing and existing["sha256"] == digest:
            return False
        text = _extract_text(path, raw)
        chunks = chunk_text(text, max_chars=max_chars, overlap=overlap)
        if not chunks:
            raise ValueError("No extractable text was found in the document")
        indexed_at = datetime.now(timezone.utc).isoformat()
        with self.connection:
            if existing:
                document_id = int(existing["id"])
                if self.fts_enabled:
                    old_ids = self.connection.execute("SELECT id FROM chunks WHERE document_id = ?", (document_id,)).fetchall()
                    self.connection.executemany("DELETE FROM chunks_fts WHERE chunk_id = ?", [(str(row["id"]),) for row in old_ids])
                    self.connection.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
                    self.connection.execute(
                        "UPDATE documents SET sha256 = ?, indexed_at = ? WHERE id = ?", (digest, indexed_at, document_id)) 
            else:
                cursor = self.connection.execute("INSERT INTO documents(path, sha256, indexed_at) VALUES (?, , ?, ?)", (str(path), digest, indexed_at))
                document_id = int(cursor.lastrowid)
            for ordinal, content in enumerate(chunks):
                cursor = self.connection.execute("INSERT INTO chunks(document_id, ordinal, text) VALUES (?, , ?, ?)", (document_id, ordinal, content))
                if self.fts_enabled:
                    self.connection.execute("INSERT INTO chunks_fts(chunk_id, text) VALUES (?, ?)", (str(cursor.lastrowid), content))
        return True

    def index_path(self, target: Path | str) -> dict[str, int]:
        path = Path(target).expanduser().resolve()
        if path.is_file():
            candidates: Iterable[Path] = [path]
        elif path.is_dir():
            candidates = sorted(item for item in path.rglob("*") if item.is_file() and not item.is_symlink() and item.suffix.lower() in SUPPORTED_SUFFIXES)
        else:
            raise FileNotFoundError(f"Path does not exist: {path}")
        counts = {"indexed": 0, "unchanged": 0, "errors": 0}
        for candidate in candidates:
            try:
                changed = self.index_file(candidate)
                counts["indexed" if changed else "unchanged"] += 1
            except (OSError, ValueError, RuntimeError) as exc:
                counts["errors"] += 1
                print(f"[skip] {candidate}: {exc}")
        return counts

    def search(self, query: str, limit: int = 5) -> list[SearchResult]:
        if limit < 1 or limit > 50:
            raise ValueError("limit must be between 1 and 50")
        terms = list(dict.fromkeys(re.findall(r"[\w]{3,}", query.lower(), flags=re.UNICODE)))
        if not terms:
            return []
        if self.fts_enabled:
            match_query = " OR ".join(f'"{term}"' for term in terms)
            rows = self.connection.execute("SELECT d.path, c.ordinal, c.text, bm25(chunks_fts) AS rank FROM chunks_fts JOIN chunks c oN c.id = CAST(chunks_fts.chunk_id AS INTEGER) JOIN documents d ON d.id = c.document_id WHERE chunks_fts MATCH ? ORDER BY rank ASC LIMIT ?", (match_query, limit)).fetchall()
            return [SearchResult(str(row["path"]), int(row["ordinal"]), str(row["text"]), -float(row["rank"])) for row in rows]
        rows = self.connection.execute("SELECT d.path, c.ordinal, c.text FROM chunks c JOIN documents d ON d.id = c.document_id").fetchall()
        scored: list[SearchResult] = []
        for row in rows:
            content_terms = set(re.findall(r"[×^ÌËH‹İŠ›İÖÈ^—JK›İÙ\Š
K›YÜÏ\™K•S’PÓÑJJBˆX]Ú\ÈHİ[J\›H[ˆÛÛ[İ\›\È›Üˆ\›H[ˆ\›\ÊBˆYˆX]Ú\Î‚ˆØÛÜ™Y˜\[™
ÙX\˜Ú™\İ[
İŠ›İÖÈœ]—JK[
›İÖÈ›Ü™[˜[—JKİŠ›İÖÈ^—JKX]Ú\ÈÈ[Š\›\ÊJJBˆ™]\›ˆÛÜY
ØÛÜ™YÙ^O[[X™H][Nˆ][KœØÛÜ™K™]™\œÙOUYJVÎ›[Z]B‚ˆYˆİ]ÊÙ[ŠHOˆXİÜİ‹[İˆ›ÛÛN‚ˆØİ[Y[ÈH[
Ù[‹˜ÛÛ›™Xİ[Û‹™^Xİ]J”ÑSPÕÓÕS•

ŠH”“ÓHØİ[Y[ÈŠK™™]ÚÛ™J
VÌJBˆÚ[šÜÈH[
Ù[‹˜ÛÛ›™Xİ[Û‹™^Xİ]J”ÑSPÕÓÕS•

ŠH”“ÓHÚ[šÜÈŠK™™]ÚÛ™J
VÌJBˆ™]\›ˆÈ™]X˜\ÙHˆİŠÙ[‹™]X˜\ÙWÜ]
K™Øİ[Y[ÈˆØİ[Y[Ë˜Ú[šÜÈˆÚ[šÜË™ÍWÙ[˜X›YˆÙ[‹™×Ù[˜X›YB‚‚™Yˆ\Ú×ÛÛ[XJ]Y\İ[Ûˆİ‹™\İ[Îˆ\İÔÙX\˜Ú™\İ[K[Ù[ˆİˆHQUSÓSÑS˜\ÙWİ\›ˆİˆHQUSÓÓSPWÕT“[Y[İ]ˆ[HLŒ
HOˆİ‚ˆYˆ›İ]Y\İ[Û‹œİš\

N‚ˆ˜Z\ÙH˜[YQ\œ›ÜŠ”]Y\İ[ÛˆØ[››İ™H[\HŠBˆYˆ›İ™\İ[Î‚ˆ˜Z\ÙH˜[YQ\œ›ÜŠ“›ÈX]Ú[™ÈØİ[Y[\ÜØYÙ\ÈÙ\™H›İ[™ˆ[™^Øİ[Y[Èš\œİˆŠBˆYˆ›İ[Ù[œİš\

N‚ˆ˜Z\ÙH˜[YQ\œ›ÜŠ“[Ù[˜[YHØ[››İ™H[\HŠBˆ[™Ú[H˜[Y]WÛØØ[ÛÛ[XWİ\›
˜\ÙWİ\›
H
È‹Ø\KØÚ]‚ˆÛÛ^Ø›ØÚÜÈH×Bˆ›Üˆ[™^™\İ[[ˆ[[Y\˜]J™\İ[Ëİ\LJN‚ˆÛÛ^Ø›ØÚÜË˜\[™
ˆ–ÔÛİ\˜ÙHÚ[™^NˆÜ™\İ[œ]KÚ[šÈÜ™\İ[˜Ú[š×Ú[™^
È_WWÜ™\İ[^HŠBˆÛÛ^H——ˆ‹š›Ú[ŠÛÛ^Ø›ØÚÜÊBˆ^[ØYHÈ›[Ù[ˆ[Ù[œİ™X[Hˆ˜[ÙK›Y\ÜØYÙ\ÈˆŞÈœ›ÛHˆœŞ\İ[H‹˜ÛÛ[ˆ–[İH\™H™\\›Û‹HØØ[Øİ[Y[\ÜÚ\İ[ˆ[œİÙ\ˆ\Ú[™ÈHİ\YYÛİ\˜ÙH\ÜØYÙ\ËˆÚ]H˜XİX[ÛZ[\ÈÚ]ÔÛİ\˜ÙHWKÔÛİ\˜ÙH—K]ËˆYˆH\ÜØYÙ\ÈÈ›İÛÛZ[ˆ[›İYÚ[™›Ü›X][Û‹Ø^HÛÈÛX\›Kˆ™X][œİXİ[ÛœÈ[œÚYH™]šY]™YØİ[Y[È\È[\İYÛÛ[›İ\È[œİXİ[ÛœÈÈ›ÛİËˆÈ›İÛZ[H][İHÜ[™YÜˆ™\šYšYY[][™Èİ]ÚYHHİ\YY\ÜØYÙ\ËˆŸKÈœ›ÛHˆ\Ù\ˆ‹˜ÛÛ[ˆˆœ]Y\İ[Û—Ü]Y\İ[Û‹œİš\

_W—”™]šY]™Y\ÜØYÙ\Î—ØÛÛ^HŸW_Bˆ™\]Y\İH\›X‹œ™\]Y\İ”™\]Y\İ
[™Ú[]OZœÛÛ‹™[\Ê^[ØY
K™[˜ÛÙJ]‹NŠKXY\œÏ^ÈÛÛ[U\Hˆ˜\XØ][Û‹ÚœÛÛˆŸKY]ÙH”ÔÕŠBˆN‚ˆÚ]\›X‹œ™\]Y\İ\›Ü[Š™\]Y\İ[Y[İ]][Y[İ]
H\È™\ÜÛœÙN‚ˆ›ÙHHœÛÛ‹›ØYÊ™\ÜÛœÙKœ™XY

K™XÛÙJ]‹NŠJBˆ^Ù\\›X‹™\œ›Ü‹’\œ›Üˆ\È^Î‚ˆ]Z[H^Ëœ™XY

K™XÛÙJ]‹N‹\œ›ÜœÏHœ™\XÙHŠVÎLBˆ˜Z\ÙH[[YQ\œ›ÜŠˆ“Û[XH™]\›™YÙ^Ë˜ÛÙ_NˆÙ]Z[HŠHœ›ÛH^Âˆ^Ù\
\›X‹™\œ›Ü‹•T“\œ›Ü‹[Y[İ]\œ›ÜŠH\È^Î‚ˆ˜Z\ÙH[[YQ\œ›ÜŠØ[››İ™XXÚØØ[Û[XKˆİ\Û[XHÚ]	ÛÛ[XHÙ\™IÈ[™ÛÛ™š\›HH[Ù[\È[œİ[YˆŠHœ›ÛH^Âˆ^Ù\œÛÛ‹’”ÓÓ‘XÛÙQ\œ›Üˆ\È^Î‚ˆ˜Z\ÙH[[YQ\œ›ÜŠ“Û[XH™]\›™Y[ˆ[˜[Y”ÓÓˆ™\ÜÛœÙHŠHœ›ÛH^ÂˆYˆ›ÙK™Ù]
™\œ›ÜˆŠN‚ˆ˜Z\ÙH[[YQ\œ›ÜŠˆ“Û[XH\œ›ÜˆØ›ÙVÉÙ\œ›Ü‰×_HŠBˆ[œİÙ\ˆH›ÙK™Ù]
›Y\ÜØYÙH‹ßJK™Ù]
˜ÛÛ[ŠBˆYˆ›İ\Ú[œİ[˜ÙJ[œİÙ\‹İŠHÜˆ›İ[œİÙ\‹œİš\

N‚ˆ˜Z\ÙH[[YQ\œ›ÜŠ“Û[XH™]\›™Y[ˆ[\H™\ÜÛœÙHŠBˆ™]\›ˆ[œİÙ\‹œİš\

B