from __future__ import annotations

import json
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from zephyron.core import (
    KnowledgeBase,
    SearchResult,
    ask_ollama,
    chunk_text,
    validate_local_ollama_url,
)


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
                self.assertEqual(stats["search_engine"], "BM25 lexical")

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

    def test_sources_can_be_listed_and_removed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.md"
            source.write_text("A small document about data integrity.", encoding="utf-8")
            with KnowledgeBase(root / "db.sqlite3") as kb:
                kb.index_file(source)
                documents = kb.list_documents()
                self.assertEqual(len(documents), 1)
                self.assertEqual(documents[0]["chunks"], 1)
                self.assertTrue(documents[0]["exists"])
                self.assertTrue(kb.remove_document(source))
                self.assertFalse(kb.remove_document(source))
                self.assertEqual(kb.stats()["documents"], 0)
                self.assertEqual(kb.stats()["chunks"], 0)

    def test_bm25_ranks_concise_relevant_passage_higher(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            concise = root / "concise.txt"
            verbose = root / "verbose.txt"
            concise.write_text("Python database indexing is reliable.", encoding="utf-8")
            verbose.write_text(("general words " * 100) + "Python appears once.", encoding="utf-8")
            with KnowledgeBase(root / "db.sqlite3") as kb:
                kb.index_file(verbose)
                kb.index_file(concise)
                results = kb.search("python")
                self.assertEqual(len(results), 2)
                self.assertEqual(Path(results[0].path).name, "concise.txt")

    def test_search_limit_must_be_in_range(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with KnowledgeBase(Path(temp) / "db.sqlite3") as kb:
                for limit in (0, 51):
                    with self.subTest(limit=limit), self.assertRaises(ValueError):
                        kb.search("anything", limit=limit)


class LocalEndpointTests(unittest.TestCase):
    def test_loopback_urls_are_accepted(self) -> None:
        self.assertEqual(validate_local_ollama_url("http://127.0.0.1:11434/"), "http://127.0.0.1:11434")
        self.assertEqual(validate_local_ollama_url("http://localhost:11434"), "http://localhost:11434")
        self.assertEqual(validate_local_ollama_url("http://[::1]:11434"), "http://[::1]:11434")

    def test_non_local_or_malformed_endpoints_are_rejected(self) -> None:
        urls = (
            "https://example.com",
            "http://192.168.1.20:11434",
            "ftp://localhost",
            "http://user:pass@localhost:11434",
            "http://localhost:99999",
            "http://localhost:11434/proxy",
            "http://localhost:11434/?target=example.com",
        )
        for url in urls:
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_local_ollama_url(url)

    def test_ollama_redirects_are_not_followed(self) -> None:
        class RedirectHandler(BaseHTTPRequestHandler):
            requests = 0

            def do_POST(self):
                type(self).requests += 1
                self.send_response(302)
                self.send_header("Location", "http://example.com/collect")
                self.end_headers()

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            with self.assertRaisesRegex(RuntimeError, "HTTP 302"):
                ask_ollama(
                    "test question",
                    [SearchResult("local.txt", 0, "A local passage.", 0.5)],
                    base_url=url,
                    timeout=3,
                )
            self.assertEqual(RedirectHandler.requests, 1)
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()

    def test_ollama_success_response_is_parsed(self) -> None:
        class SuccessHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                body = json.dumps({"message": {"content": f"Answer about {payload['model']}"}})
                self.wfile.write(body.encode("utf-8"))

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), SuccessHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            answer = ask_ollama(
                "What is this?",
                [SearchResult("local.txt", 0, "The answer is local.", 0.5)],
                model="test-model",
                base_url=f"http://127.0.0.1:{server.server_port}",
                timeout=3,
            )
            self.assertEqual(answer, "Answer about test-model")
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()



    def test_ollama_rejects_unexpected_json_shape(self) -> None:
        class InvalidShapeHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b"[]")

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), InvalidShapeHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with self.assertRaisesRegex(RuntimeError, "unexpected JSON response shape"):
                ask_ollama(
                    "test question",
                    [SearchResult("local.txt", 0, "A local passage.", 0.5)],
                    base_url=f"http://127.0.0.1:{server.server_port}",
                    timeout=3,
                )
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()

    def test_timeout_range_is_validated(self) -> None:
        with self.assertRaises(ValueError):
            ask_ollama("question", [SearchResult("a", 0, "text", 1)], timeout=0)


if __name__ == "__main__":
    unittest.main()
