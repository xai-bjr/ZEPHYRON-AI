# Architecture

## Current 0.1.0 alpha

Zephyron is currently a command-line application with a deliberately small dependency footprint.

```text
User command
    |
    v
CLI (argparse)
    |
    +---- ingest ----> file reader ----> chunker ----> SQLite database
    |
    +---- search ----> SQLite lexical retrieval
    |
    +---- ask/chat --> retrieval ----> loopback Ollama /api/chat
```

### Components

- `src/zephyron/cli.py` defines `ingest`, `search`, `ask`, `chat`, and `status` commands.
- `src/zephyron/core.py` contains chunking, file extraction, the SQLite knowledge base, retrieval, and the Ollama HTTP client.
- `tests/` exercises chunking, ingestion, re-indexing, retrieval, and local-endpoint validation.
- `pyproject.toml` provides package metadata and the `zephyron` console entry point.

### Storage

The database contains a `documents` table (canonical path, SHA-256 digest, indexing timestamp) and a `chunks` table (document relationship, ordinal, extracted text). Search currently uses a transparent lexical term matcher over stored chunks. Semantic embeddings and a dedicated full-text index are planned for a later milestone.

The default database location follows the XDG data directory convention: `$XDG_DATA_HOME/zephyron/knowledge.sqlite3`, falling back to `~/.local/share/zephyron/knowledge.sqlite3`.

### Model interface

Question answering uses Ollama's local `/api/chat` endpoint. The HTTP client accepts only loopback hostnames (`localhost`, `127.0.0.1`, or `::1`). Retrieved passages are added to the prompt with source labels. The model is asked to cite those labels and to say when the supplied passages do not answer the question.

## Deliberate non-goals in this milestone

This release does not implement vector embeddings, semantic reranking, a cloud provider, a desktop GUI, background indexing, encrypted storage, an installer, a daemon, or init-system integration. Those features require separate design, tests, and platform validation.
