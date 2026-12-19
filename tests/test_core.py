from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from zephyron.core import KnowledgeBase, chunk_text, validate_local_ollama_url


class ChunkingTests(unittest.TestCase):
    def test_empty_text_returns_no_chunks(self) -> None:
        self.assertEqual(chunk_text("   "), [])

    def test_chunks_respect_limit_and_retain_content(self) -> None:
        source = " ".join(f"token{i}" for i in range(300))
        pieces = chunk_text(source, max_chars=220, overlap=40)
        self.assertGreater(len(pieces), 1)
        self.assertTrue(all(len(piece) <= 220 for piece in pieces))
        self.assertIn("token0", pieces[0])
        self.assertIn("token299", pieces[-1])

    def test_invalid_chunk_options_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            chunk_text("content", max_chars=50)
        with self.assertRaises(ValueError):
            chunk_text("content", max_chars=100, overlap=100)


class KnowledgeBaseTests(unittest.TestCase):
    def test_index_search_and_unchanged_detection(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "networking.md"
            source.write_text(
                "# TCP networking\n\nTCP provides reliable, ordered delivery of data between applications.\n",
                encoding="utf-8",
            )
            with KnowledgeBase(root / "db.sqlite3") as kb:
                self.assertTrue(kb.index_file(source))
                self.assertFalse(kb.index_file(source))
                hits = kb.search("reliable ordered TCP delivery")
                self.assertTrue(hits)
                self.assertIn("reliable", hits[0].text)
                stats = kb.stats()
                self.assertEqual(stats["documents"], 1)
                self.assertGreaterEqual(stats["chunks"], 1)

    def test_reindex_replaces_old_chunks(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "notes.txt"
            source.write_text("The first document is about astronomy and planets.", encoding="utf-8")
            with KnowledgeBase(root / "db.sqlite3") as kb:
                kb.index_file(source)
                source.write_text("The revised document is about marine biology and coral reefs.", encoding="utf-8")
                self.assertTrue(kb.index_file(source))
                self.assertFalse(kb.search("astronomy planets"))
                self.assertTrue(kb.search("coral reefs"))
                self.assertEqual(kb.stats()["documents"], 1)

    def test_directory_ingestion_skips_unsupported_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "notes.txt").write_text("A useful note about local AI retrieval.", encoding="utf-8")
            (root / "image.bin").write_bytes(b"not text")
            with KnowledgeBase(root / "db.sqlite3") as kb:
                result = kb.index_path(root)
                self.assertEqual(result["indexed"], 1)
                self.assertEqual(result["errors"], 0)


class LocalEndpointTests(unittest.TestCase):
    def test_loopback_urls_are_accepted(self) -> None:
        self.assertEqual(validate_local_ollama_url("http://127.0.0.1:11434/"), "http://127.0.0.1:11434")
        self.assertEqual(validate_local_ollama_url("http://localhost:11434"), "http://localhost:11434")

    def test_non_local_endpoints_are_rejected(self) -> None:
        for url in ("https://example.com", "http://192.168.1.20:11434", "ftp://localhost"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_local_ollama_url(url)


if __name__ == "__main__":
    unittest.main()
