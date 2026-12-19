# Architecture

## Current 0.4.0 alpha

Zephyron is a local-first document assistant with a command-line interface and an early Tkinter desktop interface. Indexing and search work without an AI model.

```text
CLI / Tkinter desktop UI
          |
          v
   Application operations
          |
          +---- ingest/rebuild --> TXT/MD/CSV/RST/LOG/HTML/DOCX/PDF readers
          |                            |
          |                            v
          |                       paragraph-aware chunker
          |                            |
          |                            v
          |                         SQLite
          |
          +---- search --> source filter --> BM25 lexical ranker
          |
          +---- ask/chat --> retrieved passages --> loopback Ollama
          |
          +---- history --> local SQLite chat_history table
```

### Components

- `src/zephyron/cli.py` exposes `ingest`, `search`, `ask`, `chat`, `gui`, `sources`, `remove`, `rebuild`, `history`, and `status`.
- `src/zephyron/gui.py` provides desktop workflows for indexing, source listing/removal, folder rebuild, local search, Ollama Q&A, and conversation history.
- `src/zephyron/core.py` contains extraction, chunking, SQLite storage, BM25 retrieval, source management, history persistence, and the Ollama HTTP client.
- `tests/` covers ingestion formats, source management, rebuild safety, BM25 ranking, a small retrieval evaluation set, conversation storage, endpoint validation, and CLI parsing.

### Storage

The database contains a `documents` table (canonical path, SHA-256 digest, indexing timestamp), a `chunks` table (document relationship, ordinal, extracted text), and a `chat_history` table (conversation identifier, role, content, timestamp).

Search computes BM25-style lexical scores over indexed chunks, optionally restricted to one source path or directory. This remains explainable keyword retrieval, not embeddings, semantic search, or a vector database.

The default database location follows the XDG data directory convention: `$XDG_DATA_HOME/zephyron/knowledge.sqlite3`, falling back to `~/.local/share/zephyron/knowledge.sqlite3`.

The `rebuild` command refreshes all supported documents inside a selected folder and removes stale index entries only when the scan completes without file errors. It does not delete source files. Conversation history is local and can be cleared with `zephyron history --clear`.

### File handling

Supported formats: TXT, Markdown, reStructuredText, CSV, LOG, HTML, and DOCX, plus PDF when the `pdf` extra is installed. DOCX uses the `office` extra. HTML parsing uses the standard library and ignores script/style content. PDF page numbers are retained as source text labels. Individual files are limited to 25 MiB. Directory ingestion skips symbolic links and reports per-file errors.

Install optional parsers with `python -m pip install -e ".[pdf,office]"`.

### Model interface

Question answering uses Ollama's local `/api/chat` endpoint. The HTTP client accepts only `localhost`, `127.0.0.1`, or `::1`, rejects URL credentials and paths, disables HTTP redirects, applies a bounded timeout, and caps response size. Retrieved passages are labelled as untrusted data. The model is asked to cite source labels and to say when the passages do not answer the question.

These controls reduce accidental remote requests; they do not eliminate prompt injection, model errors, operating-system compromise, or vulnerabilities in Ollama itself.

## Deliberate non-goals in this milestone

This release does not implement vector embeddings, semantic reranking, a cloud provider, encrypted storage, an installer, a daemon, or init-system integration. Conversation history currently uses one default local conversation and still needs multi-conversation management and export controls. The desktop interface is an early functional release and requires real-device usability and accessibility testing.
