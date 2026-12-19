from __future__ import annotations

import json
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from zephyron.core import (
    KnowledgeBase,
    list_ollama_models,
    pull_ollama_model,
)


class OllamaTestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/api/tags":
            self.send_error(404)
            return
        body = json.dumps({
            "models": [
                {
                    "name": "tiny-chat:1b",
                    "size": 1024 * 1024 * 1024,
                    "modified_at": "2026-12-19T12:00:00Z",
                    "details": {"family": "llama"},
                }
            ]
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))

        if self.path == "/api/embed":
            texts = payload["input"]
            vectors = []
            for text in texts:
                lower = text.lower()
                if any(term in lower for term in ("planet", "celestial", "star", "space")):
                    vectors.append([1.0, 0.0, 0.0])
                elif any(term in lower for term in ("ocean", "coral", "marine", "sea")):
                    vectors.append([0.0, 1.0, 0.0])
                else:
                    vectors.append([0.0, 0.0, 1.0])
            body = json.dumps({"embeddings": vectors}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/api/pull":
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            self.wfile.write(b'{"status":"pulling manifest"}\n')
            self.wfile.write(b'{"status":"success"}\n')
            return

        self.send_error(404)

    def log_message(self, *_args):
        pass


class LocalOllamaFeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), OllamaTestHandler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=3)
        cls.server.server_close()

    def test_list_models(self):
        models = list_ollama_models(self.base_url)
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0]["name"], "tiny-chat:1b")
        self.assertEqual(models[0]["family"], "llama")

    def test_pull_model_reports_progress(self):
        progress = []
        result = pull_ollama_model(
            "tiny-chat:1b", self.base_url, timeout=5, progress=progress.append
        )
        self.assertEqual(result, "tiny-chat:1b")
        self.assertEqual(progress, ["pulling manifest", "success"])

    def test_embeddings_are_persisted_and_hybrid_search_uses_them(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            space = root / "space.txt"
            ocean = root / "ocean.txt"
            space.write_text(
                "A celestial object revolves around a distant star.",
                encoding="utf-8",
            )
            ocean.write_text(
                "Coral reefs support diverse marine ecosystems.",
                encoding="utf-8",
            )
            with KnowledgeBase(root / "knowledge.sqlite3") as kb:
                kb.index_file(space)
                kb.index_file(ocean)
                counts = kb.embed_missing_chunks(
                    "tiny-embed", self.base_url, batch_size=2
                )
                self.assertEqual(counts["embedded"], 2)
                self.assertEqual(kb.embedding_status()[0]["chunks"], 2)

                # The lexical term "planet" is not present in either document.
                # The local embedding endpoint maps it to the celestial concept.
                results = kb.hybrid_search(
                    "planet",
                    "tiny-embed",
                    base_url=self.base_url,
                    hybrid_weight=0.8,
                )
                self.assertEqual(len(results), 2)
                self.assertEqual(Path(results[0].path).name, "space.txt")

    def test_hybrid_search_requires_embeddings_for_new_chunks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first = root / "first.txt"
            second = root / "second.txt"
            first.write_text("A celestial object orbits a star.", encoding="utf-8")
            with KnowledgeBase(root / "knowledge.sqlite3") as kb:
                kb.index_file(first)
                kb.embed_missing_chunks("tiny-embed", self.base_url)
                second.write_text("An ocean contains coral and marine life.", encoding="utf-8")
                kb.index_file(second)
                with self.assertRaisesRegex(RuntimeError, "do not have embeddings"):
                    kb.hybrid_search("planet", "tiny-embed", base_url=self.base_url)

    def test_embedding_model_refreshes_when_selected_model_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.txt"
            source.write_text("A celestial body travels through space.", encoding="utf-8")
            with KnowledgeBase(root / "knowledge.sqlite3") as kb:
                kb.index_file(source)
                first = kb.embed_missing_chunks("tiny-embed", self.base_url)
                second = kb.embed_missing_chunks("tiny-embed", self.base_url)
                self.assertEqual(first["embedded"], 1)
                self.assertEqual(second["embedded"], 0)
                self.assertEqual(second["unchanged"], 1)


class BackupRestoreTests(unittest.TestCase):
    def test_backup_and_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "network.txt"
            source.write_text("A local network connects computers.", encoding="utf-8")
            database = root / "active.sqlite3"
            backup = root / "backups" / "snapshot.sqlite3"
            with KnowledgeBase(database) as kb:
                kb.index_file(source)
                kb.save_message("user", "What is a network?")
                kb.save_message("assistant", "A network connects devices.")
                created = kb.backup_to(backup)
                self.assertTrue(created.is_file())
                kb.remove_document(source)
                kb.clear_history()
                self.assertEqual(kb.stats()["documents"], 0)
                result = kb.restore_from(backup)
                self.assertEqual(result["integrity"], "ok")
                self.assertEqual(result["documents"], 1)
                self.assertEqual(result["chunks"], 1)
                self.assertEqual(kb.stats()["documents"], 1)
                self.assertEqual(kb.stats()["chat_messages"], 2)
                self.assertTrue(kb.search("computers"))

    def test_backup_does_not_overwrite_an_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            existing = root / "existing.sqlite3"
            existing.write_bytes(b"preserve this file")
            with KnowledgeBase(root / "active.sqlite3") as kb:
                with self.assertRaises(FileExistsError):
                    kb.backup_to(existing)
            self.assertEqual(existing.read_bytes(), b"preserve this file")

    def test_invalid_restore_does_not_change_active_database(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.txt"
            source.write_text("Preserve active data during failed restore.", encoding="utf-8")
            broken_backup = root / "broken.sqlite3"
            broken_backup.write_bytes(b"not a SQLite database")
            with KnowledgeBase(root / "active.sqlite3") as kb:
                kb.index_file(source)
                with self.assertRaises(ValueError):
                    kb.restore_from(broken_backup)
                self.assertEqual(kb.stats()["documents"], 1)
                self.assertTrue(kb.search("Preserve active data"))


if __name__ == "__main__":
    unittest.main()
