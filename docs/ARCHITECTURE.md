# Architecture

## Current 0.5.0 alpha

Zephyron is a local-first document assistant with a Python CLI and Tkinter desktop interface. Its knowledge index, conversation history, and optional vector embeddings are stored in SQLite.

    CLI / Tkinter desktop UI
              |
              +---- ingest / rebuild --> TXT / MD / CSV / RST / LOG / HTML / DOCX / PDF
              |                                  |
              |                                  v
              |                           paragraph-aware chunks
              |                                  |
              |                                  v
              |                                SQLite
              |
              +---- search ----> BM25 lexical ranking
              |                   |
              |                   +---- optional Ollama query embedding
              |                                 |
              |                                 v
              |                           cosine similarity
              |                                 |
              |                                 v
              |                         hybrid result ranking
              |
              +---- ask / chat --> retrieved source passages --> loopback Ollama
              |
              +---- backup / restore --> SQLite online backup + integrity checks

## Components

- src/zephyron/cli.py exposes ingestion, search, Q&A, desktop launch, source management, rebuild, history, model controls, embedding generation, and backup/restore commands.
- src/zephyron/gui.py provides document indexing, source browsing, rebuild, lexical/semantic search, local model controls, Q&A, and local history.
- src/zephyron/core.py contains extraction, chunking, SQLite persistence, BM25 ranking, vector embedding storage, hybrid ranking, Ollama HTTP, and backup/restore operations.
- tests/ includes format fixtures, retrieval evaluation, local Ollama endpoint simulations, and backup/restore tests.
- scripts/ and packaging/linux/ contain user-level installation and desktop launcher files.

## Storage

SQLite stores documents and SHA-256 hashes, extracted chunks, optional vector embeddings, and local chat messages. Chunk embeddings are stored as float32 vectors, keyed by chunk ID and model name. Only one embedding model's vector is retained per chunk at a time; changing the embedding model regenerates vectors for that model.

Lexical retrieval uses BM25. Hybrid retrieval combines normalized lexical scores with cosine similarity from an Ollama embedding model. Hybrid mode requires a complete embedding set for the selected model. If new files are indexed later, run zephyron embed --model MODEL again before hybrid search. Lexical search remains available without Ollama.

The default database path is $XDG_DATA_HOME/zephyron/knowledge.sqlite3, falling back to ~/.local/share/zephyron/knowledge.sqlite3.

## Document extraction

Supported inputs are TXT, Markdown, reStructuredText, CSV, LOG, HTML, DOCX, and optional PDF. HTML uses the standard library and ignores script/style/noscript/SVG content. DOCX uses python-docx; PDF uses pypdf. Individual source files are capped at 25 MiB; directory ingestion skips symbolic links.

Install parser extras with python -m pip install -e ".[all-documents]".

## Local model interface

Ollama is accessed only through loopback HTTP(S) URLs. Redirects are disabled, response sizes and request timeouts are bounded, and retrieved document passages are labelled as untrusted context. Model listing, pull, chat, and embedding calls all use the same local-only endpoint validation.

The default chat model is llama3.2:1b. The default embedding model is nomic-embed-text, but embedding is opt-in. Models are downloaded and managed by the user's local Ollama installation.

## Backup and restore

Backups use SQLite's online backup API rather than copying a live database/WAL pair. Existing backup files are not overwritten. Restore validates SQLite integrity and required tables before replacing the active database, then migrates optional tables forward. The CLI asks for explicit confirmation unless --yes is supplied.

## Linux installation

scripts/install_linux.sh creates a user-owned virtual environment and desktop-menu entry; scripts/uninstall_linux.sh removes the launcher and optionally the runtime but preserves local data. This installer has not yet been exercised on the target Linux machine.

## Known limitations

The database and embeddings are not encrypted. Conversation history is a single default local conversation, not a full multi-chat workspace. There is no remote provider, cross-device sync, system daemon, GPU performance certification, signed installer, or independent security certification. The target Linux desktop and hardware still require real-world validation.
