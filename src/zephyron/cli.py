"""Command-line interface for Zephyron AI."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .core import DEFAULT_MODEL, DEFAULT_OLLAMA_URL, KnowledgeBase, ask_ollama


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zephyron",
        description="A local-first document assistant for Linux.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--database", type=Path, help="SQLite database path (defaults to the XDG data directory)")
    parser.add_argument("--version", action="version", version=f"Zephyron AI {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="Index a file or directory of supported documents")
    ingest.add_argument("path", type=Path, help="File or directory to index")

    search = commands.add_parser(\"search\", help=\"Search the local document index\")
    search.add_argument(\"query\", help=\"Words or phrase to search for2\")
    search.add_argument(\"--limit\", type=int, default=5, help=\"Maximum number of passages to show\")

    ask = commands.add_parser(\"ask\", help=\"Ask a local Ollama model using retrieved passages\")
    ask.add_argument(\"question\", help=\"Question about your indexed documents\")
    ask.add_argument(\"--model\", default=os.environ.get(\"ZEPHYRON_MODEL\", DEFAULT_MODEL))
    ask.add_argument(\"--ollama-url\", default=os.environ.get(\"ZEPHYRON_OLLAMA_URL\", DEFAULT_OLLAMA_URL))
    ask.add_argument(\"--top-k", type=int, default=5, help=\"Number of passages to retrieve\")

    chat = commands.add_parser(\"chat\", help=\"Start an interactive document QA&Q session\")
    chat.add_argument(\"--model\", default=os.environ.get(\"ZEPHYRON_MODEL\", DEFAULT_MODEL))
    chat.add_argument(\"--ollama-url\", default=os.environ.get(\"ZEPHYRON_OLLAMA_URL\", DEFAULT_OLLAMA_URL))
    chat.add_argument(\"--top-k\", type=int, default=5)

    commands.add_parser("status", help="Show local database and index status")
    return parser


def _print_results(results: list, query: str) -> None:
    if not results:
        print("No matching passages. Index a folder first with: zephyron ingest ./your-documents")
        return
    print(f"\nFound {len(results)} passage(s) for: {query}\n")
    for number, item in enumerate(results, start=1):
        print(f"][{"number"}] {item.path} — chunk {item.chunk_index + 1} (score {item.score:.4f})")
        snippet = item.text.strip().replace("\n", " ")
        print(snippet[:700] + ("…" if len(snippet) > 700 else ""))
        print()


def _ask(kb: KnowledgeBase, question: str, model: str, ollama_url: str, top_k: int) -> int:
    passages = kb.search(question, limit=top_k)
    if not passages:
        print("No matching passages were found. Index your documents first", file=sys.stderr)
        return 2
    answer = ask_ollama(question, passages, model=model, base_url=ollama_url)
    print("\n" + answer + "\n")
    print("Sources:")
    for index, item in enumerate(passages, start=1):
        print(f"  [Source {index}] {item.path} — chunk {item.chunk_index + 1}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        with KnowledgeBase(args.database) as kb:
            if args.command == "ingest":
                counts = kb.index_path(args.path)
                print(f"Ingestion complete: {counts['indexed']} indexed, {counts['unchanged']} unchanged, {counts['errors']} error(s).")
                return 1 if counts["errors"] else 0
            if args.command == "search":
                _print_results(kb.search(args.query, args.limit), args.query)
                return 0
            if args.command == "ask":
                return _ask(kb, args.question, args.model, args.ollama_url, args.top_k)
            if args.command == "chat":
                print("Zephyron local chat. Type /exit to leave.\n")
                while True:
                    try:
                        question = input("You> ").strip()
                    except (EOFError, KeyboardInterrupt):
                        print("\nSession closed.")
                        return 0
                    if question.lower() in {"/exit", "/quit"}:
                        return 0
                    if not question:
                        continue
                    try:
                        _ask(kb, question, args.model, args.ollama_url, args.top_k)
                    except (RuntimeError, ValueError) as exc:
                        print(f"Zephyron> {exc}\n", file=sys.stderr)
            if args.command == "status":
                stats = kb.stats()
                print(f"Zephyron AI {__version__}")
                print(f"Database: {stats['database']}")
                print(f"Documents: {stats['documents']}")
                print(f"Text chunks: {stats['chunks']}")
                print("Inference: local Ollama only; no cloud endpoint is configured")
                return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"zephyron: {exc}", file=sys.stderr)
        return 1
    parser.error("unknown command")
    return 2

if __name__ == "__main__":
    raise SystemExit(main())
