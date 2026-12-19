"""Command-line interface for Zephyron AI."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .core import (
    DEFAULT_MODEL, DEFAULT_OLLAMA_URL, KnowledgeBase, ask_ollama,
    list_ollama_models, pull_ollama_model,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zephyron",
        description="A local-first document assistant for Linux.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--database", type=Path, help="SQLite database path")
    parser.add_argument("--version", action="version", version=f"Zephyron AI {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="Index supported documents")
    ingest.add_argument("path", type=Path)

    search = commands.add_parser("search", help="Search the local document index")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=5)
    search.add_argument("--source", type=Path, help="Restrict search to a file or directory")
    search.add_argument("--semantic-model", help="Use hybrid retrieval with precomputed Ollama embeddings")
    search.add_argument("--ollama-url", default=os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL))
    search.add_argument("--hybrid-weight", type=float, default=0.55)

    ask = commands.add_parser("ask", help="Ask your local Ollama model about indexed documents")
    ask.add_argument("question")
    ask.add_argument("--model", default=os.environ.get("ZEPHYRON_MODEL", DEFAULT_MODEL))
    ask.add_argument("--ollama-url", default=os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL))
    ask.add_argument("--top-k", type=int, default=5)
    ask.add_argument("--embedding-model", default=os.environ.get("ZEPHYRON_EMBEDDING_MODEL"))

    chat = commands.add_parser("chat", help="Start an interactive document Q&A session")
    chat.add_argument("--model", default=os.environ.get("ZEPHYRON_MODEL", DEFAULT_MODEL))
    chat.add_argument("--ollama-url", default=os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL))
    chat.add_argument("--top-k", type=int, default=5)
    chat.add_argument("--embedding-model", default=os.environ.get("ZEPHYRON_EMBEDDING_MODEL"))

    commands.add_parser("gui", help="Open the local desktop application")
    commands.add_parser("sources", help="List documents stored in the local index")
    rebuild = commands.add_parser("rebuild", help="Re-index a path and remove stale entries in that scope")
    rebuild.add_argument("path", type=Path)
    history = commands.add_parser("history", help="View or clear local conversation history")
    history.add_argument("--clear", action="store_true", help="Delete the saved local conversation history")
    embed = commands.add_parser("embed", help="Create local semantic vectors for indexed chunks")
    embed.add_argument("--model", default=os.environ.get("ZEPHYRON_EMBEDDING_MODEL", "nomic-embed-text"))
    embed.add_argument("--batch-size", type=int, default=16)
    embed.add_argument("--ollama-url", default=os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL))
    models = commands.add_parser("models", help="List locally installed Ollama models")
    models.add_argument("--ollama-url", default=os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL))
    pull = commands.add_parser("pull-model", help="Download a model into local Ollama storage")
    pull.add_argument("model")
    pull.add_argument("--ollama-url", default=os.environ.get("ZEPHYRON_OLLAMA_URL", DEFAULT_OLLAMA_URL))
    backup = commands.add_parser("backup", help="Create a consistent local database backup")
    backup.add_argument("destination", type=Path)
    restore = commands.add_parser("restore", help="Restore the local database from a validated backup")
    restore.add_argument("source", type=Path)
    restore.add_argument("--yes", action="store_true", help="Skip the interactive restore confirmation")
    remove = commands.add_parser("remove", help="Remove a document from the local index")
    remove.add_argument("path", type=Path)

    commands.add_parser("status", help="Show local index status")
    return parser


def show_results(results: list, query: str) -> None:
    if not results:
        print("No matching passages. Ingest a folder first: zephyron ingest ./documents")
        return
    print(f"\nFound {len(results)} passage(s) for: {query}\n")
    for number, item in enumerate(results, start=1):
        print(f"[{number}] {item.path} — chunk {item.chunk_index + 1} (BM25 {item.score:.3f})")
        snippet = item.text.strip().replace("\n", " ")
        print(snippet[:700] + ("…" if len(snippet) > 700 else "") + "\n")


def answer(
    kb: KnowledgeBase, question: str, model: str, url: str, top_k: int,
    embedding_model: str | None = None,
) -> int:
    passages = (
        kb.hybrid_search(question, embedding_model, limit=top_k, base_url=url)
        if embedding_model else kb.search(question, limit=top_k)
    )
    if not passages:
        print("No matching passages. Ingest documents first.", file=sys.stderr)
        return 2
    response = ask_ollama(question, passages, model=model, base_url=url)
    kb.save_message("user", question)
    kb.save_message("assistant", response)
    print("\n" + response + "\n")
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
                print(
                    f"Ingestion: {counts['indexed']} indexed, {counts['unchanged']} unchanged, "
                    f"{counts['errors']} error(s)."
                )
                return 1 if counts["errors"] else 0

            if args.command == "search":
                results = (
                    kb.hybrid_search(
                        args.query, args.semantic_model, limit=args.limit, source=args.source,
                        base_url=args.ollama_url, hybrid_weight=args.hybrid_weight,
                    )
                    if args.semantic_model else kb.search(args.query, args.limit, source=args.source)
                )
                show_results(results, args.query)
                return 0

            if args.command == "ask":
                return answer(kb, args.question, args.model, args.ollama_url, args.top_k, args.embedding_model)

            if args.command == "chat":
                print("Zephyron local chat. Type /exit to leave.")
                while True:
                    try:
                        question = input("\nYou> ").strip()
                    except (EOFError, KeyboardInterrupt):
                        print("\nSession closed.")
                        return 0
                    if question.lower() in {"/exit", "/quit"}:
                        return 0
                    if question:
                        try:
                            answer(kb, question, args.model, args.ollama_url, args.top_k, args.embedding_model)
                        except (RuntimeError, ValueError) as exc:
                            print(f"Zephyron: {exc}", file=sys.stderr)

            if args.command == "gui":
                try:
                    from .gui import launch
                    launch(args.database)
                except ImportError as exc:
                    raise RuntimeError(
                        "Tkinter is required for the desktop app. Install your OS package "
                        "for python3-tk/python3-tkinter, then run `zephyron gui` again."
                    ) from exc
                return 0

            if args.command == "rebuild":
                counts = kb.rebuild_path(args.path)
                print(
                    f"Rebuild: {counts['indexed']} indexed, {counts['unchanged']} unchanged, "
                    f"{counts['removed']} stale entries removed, {counts['errors']} error(s)."
                )
                return 1 if counts["errors"] else 0

            if args.command == "history":
                if args.clear:
                    removed = kb.clear_history()
                    print(f"Deleted {removed} saved message(s) from local history.")
                    return 0
                messages = kb.get_history()
                if not messages:
                    print("No saved conversation history.")
                    return 0
                for item in messages:
                    print(f"[{item['created_at']}] {item['role'].upper()}\n{item['content']}\n")
                return 0

            if args.command == "models":
                models = list_ollama_models(base_url=args.ollama_url)
                if not models:
                    print("No Ollama models installed. Use: zephyron pull-model llama3.2:1b")
                    return 0
                print("Locally installed Ollama models:")
                for model_info in models:
                    size_gib = int(model_info["size"]) / (1024 ** 3)
                    print(f"- {model_info['name']} · {size_gib:.2f} GiB · {model_info['family']}")
                return 0

            if args.command == "pull-model":
                def report(status: str) -> None:
                    print(f"[ollama] {status}", flush=True)
                pulled = pull_ollama_model(args.model, base_url=args.ollama_url, progress=report)
                print(f"Model ready: {pulled}")
                return 0

            if args.command == "embed":
                counts = kb.embed_missing_chunks(
                    args.model, base_url=args.ollama_url, batch_size=args.batch_size
                )
                print(
                    f"Embeddings: {counts['embedded']} created, "
                    f"{counts['unchanged']} already current."
                )
                return 0

            if args.command == "backup":
                destination = kb.backup_to(args.destination)
                print(f"Verified database backup created: {destination}")
                return 0

            if args.command == "restore":
                if not args.yes:
                    try:
                        answer_confirm = input(
                            f"Restore {args.source} over the active database? Type RESTORE to continue: "
                        ).strip()
                    except (EOFError, KeyboardInterrupt):
                        print("Restore cancelled.")
                        return 1
                    if answer_confirm != "RESTORE":
                        print("Restore cancelled.")
                        return 1
                result = kb.restore_from(args.source)
                print(
                    f"Database restored and verified: {result['documents']} documents, "
                    f"{result['chunks']} chunks."
                )
                return 0

            if args.command == "sources":
                documents = kb.list_documents()
                if not documents:
                    print("No indexed documents. Add a folder with: zephyron ingest ./documents")
                    return 0
                print(f"Indexed documents: {len(documents)}\n")
                for item in documents:
                    marker = "present" if item["exists"] else "missing from disk"
                    print(f"- {item['path']}")
                    print(f"  {item['chunks']} chunk(s) · {marker} · indexed {item['indexed_at']}")
                return 0

            if args.command == "remove":
                if kb.remove_document(args.path):
                    print(f"Removed from index: {args.path.expanduser().resolve()}")
                    return 0
                print(f"Document is not in the index: {args.path.expanduser().resolve()}", file=sys.stderr)
                return 1

            if args.command == "status":
                stats = kb.stats()
                print(f"Zephyron AI {__version__}")
                print(f"Database: {stats['database']}")
                print(f"Documents: {stats['documents']}")
                print(f"Text chunks: {stats['chunks']}")
                print(f"Search engine: {stats['search_engine']}")
                print(f"Saved chat messages: {stats['chat_messages']}")
                print(f"Embedding models: {len(kb.embedding_status())}")
                print("Model endpoint: loopback Ollama only; redirects are disabled")
                return 0

    except (OSError, ValueError, RuntimeError) as exc:
        print(f"zephyron: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
