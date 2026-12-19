from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from zephyron.core import KnowledgeBase


class RetrievalEvaluationTests(unittest.TestCase):
    """Small fixed retrieval set guarding against accidental ranking regressions."""

    def test_mean_reciprocal_rank_on_reference_questions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            documents = {
                "tcp.txt": (
                    "TCP is a transport protocol. It provides reliable, ordered packet delivery "
                    "using acknowledgements, retransmission, and sequence numbers."
                ),
                "udp.txt": (
                    "UDP is a lightweight connectionless transport protocol. It does not guarantee "
                    "delivery, ordering, or retransmission."
                ),
                "solar.txt": (
                    "Solar energy is captured by photovoltaic cells and converted into electrical power."
                ),
                "plants.txt": (
                    "Photosynthesis uses chlorophyll to capture light energy. Plants convert water "
                    "and carbon dioxide into glucose and oxygen."
                ),
                "genetics.txt": (
                    "DNA has a double helix structure. Complementary base pairs are adenine-thymine "
                    "and cytosine-guanine."
                ),
                "cells.txt": (
                    "The cell membrane controls the movement of substances into and out of a cell."
                ),
            }
            with KnowledgeBase(root / "eval.sqlite3") as kb:
                for name, content in documents.items():
                    path = root / name
                    path.write_text(content, encoding="utf-8")
                    kb.index_file(path)

                questions = [
                    ("tcp reliable ordered packet delivery", "tcp.txt"),
                    ("photosynthesis chlorophyll light energy", "plants.txt"),
                    ("DNA double helix complementary base pairs", "genetics.txt"),
                ]
                reciprocal_ranks = []
                for query, expected in questions:
                    results = kb.search(query, limit=6)
                    rank = next(
                        (position for position, item in enumerate(results, start=1)
                         if Path(item.path).name == expected),
                        None,
                    )
                    reciprocal_ranks.append(0.0 if rank is None else 1.0 / rank)

                mean_reciprocal_rank = sum(reciprocal_ranks) / len(reciprocal_ranks)
                self.assertGreaterEqual(mean_reciprocal_rank, 0.8)


if __name__ == "__main__":
    unittest.main()
