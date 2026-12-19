# Architecture

## Current 0.3.0 alpha

Zephyron is a local-first document assistant with a Python command-line interface and an early Tkinter desktop interface. Indexing and search work without an AI model.

```text
CLI / Tkinter desktop UI
          |
          v
   Application operations
          |
          +---- ingest ----> safe file reader ----> chunker ----> SQLite
          |
          +---- search ----> BM25 lexical ranker ----> source passages
          |
          +---- sources/remove ----> document metadata and cascading chunk deletion
          |
          +---- ask/chat --> BM25 retrieval ----> loopback-only Ollama /api/chat
```

### Components

- `src/zephyron/cli.py` exposes `ingest`, `search`, `ask`, `chat`, `gui`, `sources`, `remove`, and `status`.
- `src/zephyron/gui.py` provides a basic desktop window for indexing, source listing/removal, local search, and Ollama Q&A. Long-running operations use worker threads; SQLite connections are opened inside the worker rather than shared across threads.
- `src/zephyron/core.py` contains chunking, file extraction, the SQLite knowledge base, BM25 retrieval, and the Ollama HTTP client.
- `tests/` covers indexing, re-indexing, ranking, source management, URL validation, redirect blocking, and CLI parsing.
- `pyproject.toml` defines package metadata and the `zephyron` console entry point.

### Storage

The database contains a `documents` table (canonical path, SHA-256 digest, indexing timestamp) and a `chunks` table (document relationship, ordinal, extracted text). Search computes BM25-style lexical scores over indexed chunks. It is explainable keyword retrieval, not embeddings, semantic search, or a vector database.

The default database location follows the XDG data directory convention: `$XDG_DATA_HOME/zephyron/knowledge.sqlite3`, falling back to `~/.local/share/zephyron/knowledge.sqlite3`.

The `sources` command and desktop library list indexed paths, chunk counts, timestamps, and whether the original file is still present. The `remove` command deletes the selected document record; SQLite's foreign-key cascade deletes its chunks. It does not delete the original file.

### File handling

Supported inputs are TXT, Markdown, reStructuredText, CSV, LOG, and optional PDF (via the `pdf` extra). Individual files are limited to 25 MiB. Unsupported files and per-file ingestion errors are reported and skipped. Directory ingestion does not follow symlinks.

### Model interface

Question answering uses Ollama's local `/api/chat` endpoint. The HTTP client accepts only `localhost`, `127.0.0.1`, or `::1`, rejects URL credentials and paths, disables HTTP redirects, applies a bounded timeout, and caps response size. Retrieved passages are labelled as untrusted data. The model is asked to cite source labels and to say when the passages do not answer the question.

These controls reduce accidental remote requests; they do not eliminate prompt injection, model errors, operating-system compromise, or vulnerabilities in Ollama itself.

## Deliberate non-goals in this milestone

This release does not implement vector embeddings, semantic reranking, a cloud provider, conversation history, background indexing, encrypted storage, an installer, a daemon, or init-system integration. The desktop interface is a functional first pass and still needs accessibility, broader interaction testing, and usability refinement.
