from __future__ import annotations

import json
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from zephyron.core import (
    KnowledgeBase,
    SearchResult,
    ask_ollama,
    chunk_text,
    extract_text,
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

    def test_paragraph_boundary_is_preferred(self) -> None:
        first = "First paragraph " + ("alpha " * 10)
        second = "Second paragraph " + ("beta " * 10)
        pieces = chunk_text(first + "\n\n" + second, max_chars=120, overlap=20)
        self.assertGreaterEqual(len(pieces), 2)
        self.assertNotIn("\n\n", pieces[0])
        self.assertIn("First paragraph", pieces[0])
        self.assertTrue(any("Second paragraph" in piece for piece in pieces))

    def test_invalid_chunk_options_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            chunk_text("content", max_chars=50)
        with self.assertRaises(ValueError):
            chunk_text("content", max_chars=100, overlap=100)


class ExtractionTests(unittest.TestCase):
    def test_html_extraction_removes_scripts_and_styles(self) -> None:
        source = b"""
        <html><head><title>Private title</title><style>.hide { display:none }</style></head>
        <body><h1>Network Security</h1><p>Firewalls inspect traffic.</p>
        <script>steal_credentials()</script></body></html>
        """
        result = extract_text(Path("notes.html"), source)
        self.assertIn("Network Security", result)
        self.assertIn("Firewalls inspect traffic.", result)
        self.assertNotIn("steal_credentials", result)
        self.assertNotIn("display:none", result)


    def test_invalid_pdf_reports_a_read_error(self) -> None:
        class BrokenReader:
            def __init__(self, *_args, **_kwargs):
                raise ValueError("broken file")

        with patch("pypdf.PdfReader", BrokenReader):
            with self.assertRaisesRegex(ValueError, "Could not read PDF"):
                extract_text(Path("broken.pdf"), b"%PDF-1.4 bad")

    def test_docx_extracts_paragraphs_and_tables(self) -> None:
        from docx import Document
        from io import BytesIO

        document = Document()
        document.add_heading("System Design", level=1)
        document.add_paragraph("A service has a clear responsibility.")
        table = document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Component"
        table.rows[0].cells[1].text = "Purpose"
        stream = BytesIO()
        document.save(stream)

        result = extract_text(Path("architecture.docx"), stream.getvalue())
        self.assertIn("System Design", result)
        self.assertIn("A service has a clear responsibility.", result)
        self.assertIn("Component | Purpose", result)

    def test_pdf_pages_keep_page_labels(self) -> None:
        class Page:
            def __init__(self, text):
                self.text = text

            def extract_text(self):
                return self.text

        class Reader:
            def __init__(self, *_args, **_kwargs):
                self.pages = [Page("First page text"), Page("Second page text")]

        with patch("pypdf.PdfReader", Reader):
            result = extract_text(Path("sample.pdf"), b"%PDF-1.4 fake")
        self.assertIn("[Page 1]", result)
        self.assertIn("[Page 2]", result)
        self.assertIn("Second page text", result)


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
                self.assertEqual(stats["search_engine"], "BM25 lexical with optional Ollama hybrid")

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

    def test_search_can_be_scoped_to_a_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder_a = root / "department-a"
            folder_b = root / "department-b"
            folder_a.mkdir()
            folder_b.mkdir()
            (folder_a / "a.txt").write_text("Local network firewalls protect servers.", encoding="utf-8")
            (folder_b / "b.txt").write_text("Local network routers connect computers.", encoding="utf-8")
            with KnowledgeBase(root / "db.sqlite3") as kb:
                kb.index_path(folder_a)
                kb.index_path(folder_b)
                all_hits = kb.search("local network")
                scoped_hits = kb.search("local network", source=folder_a)
                self.assertEqual(len(all_hits), 2)
                self.assertEqual(len(scoped_hits), 1)
                self.assertTrue(str(folder_a) in scoped_hits[0].path)

    def test_rebuild_removes_only_stale_documents_in_scope(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "knowledge"
            folder.mkdir()
            keep = folder / "keep.txt"
            stale = folder / "stale.txt"
            outside = root / "outside.txt"
            keep.write_text("Keep this indexed document.", encoding="utf-8")
            stale.write_text("This source will be removed.", encoding="utf-8")
            outside.write_text("Keep an unrelated outside document.", encoding="utf-8")
            with KnowledgeBase(root / "db.sqlite3") as kb:
                kb.index_path(folder)
                kb.index_file(outside)
                stale.unlink()
                result = kb.rebuild_path(folder)
                self.assertEqual(result["errors"], 0)
                self.assertEqual(result["removed"], 1)
                paths = {str(item["path"]) for item in kb.list_documents()}
                self.assertIn(str(keep.resolve()), paths)
                self.assertIn(str(outside.resolve()), paths)
                self.assertNotIn(str(stale.resolve()), paths)

    def test_rebuild_keeps_stale_entries_if_scan_has_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "knowledge"
            folder.mkdir()
            stale = folder / "stale.txt"
            unreadable = folder / "empty.txt"
            stale.write_text("This source has a previous valid index.", encoding="utf-8")
            with KnowledgeBase(root / "db.sqlite3") as kb:
                kb.index_file(stale)
                stale.unlink()
                unreadable.write_text("   ", encoding="utf-8")
                result = kb.rebuild_path(folder)
                self.assertEqual(result["errors"], 1)
                self.assertEqual(result["removed"], 0)
                self.assertEqual(kb.stats()["documents"], 1)

    def test_search_limit_must_be_in_range(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with KnowledgeBase(Path(temp) / "db.sqlite3") as kb:
                for limit in (0, 51):
                    with self.subTest(limit=limit), self.assertRaises(ValueError):
                        kb.search("anything", limit=limit)


class ConversationHistoryTests(unittest.TestCase):
    def test_history_persists_by_conversation_and_can_be_cleared(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "db.sqlite3"
            with KnowledgeBase(database) as kb:
                kb.save_message("user", "How does TCP work?")
                kb.save_message("assistant", "TCP provides reliable delivery.")
                kb.save_message("user", "Separate conversation", conversation_id="second")
                history = kb.get_history()
                self.assertEqual([item["role"] for item in history], ["user", "assistant"])
                self.assertEqual(history[1]["content"], "TCP provides reliable delivery.")
                self.assertEqual(kb.clear_history(), 2)
                self.assertEqual(kb.get_history(), [])
                self.assertEqual(len(kb.get_history("second")), 1)

    def test_invalid_history_messages_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with KnowledgeBase(Path(temp) / "db.sqlite3") as kb:
                for role, content in (("tool", "not allowed"), ("user", "  ")):
                    with self.subTest(role=role), self.assertRaises(ValueError):
                        kb.save_message(role, content)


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
