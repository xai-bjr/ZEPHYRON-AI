# Zephyron AI

[![Python CI](https://github.com/xai-bjr/ZEPHYRON-AI/actions/workflows/python-ci.yml/badge.svg?branch=main)](https://github.com/xai-bjr/ZEPHYRON-AI/actions/workflows/python-ci.yml) · [Architecture](docs/ARCHITECTURE.md) · [Security notes](docs/SECURITY.md)

**A local-first document assistant for Linux.** Zephyron indexes files on your machine, retrieves relevant passages from a local SQLite knowledge base, and can send those passages to a language model running on the same machine through [Ollama](https://ollama.com/).

> **Project status — 0.5.0 alpha:** this repository now contains a functional command-line application and a first desktop interface with persistent local conversation history. A user-level Linux installer script is included, but there is no distro-native or signed binary package. Linux distribution compatibility and hardware performance have not yet been benchmarked.

## Architecture at a glance

```mermaid
flowchart LR
    A[Local files] --> B[Document parsers]
    B --> C[SQLite document and chunk store]
    C --> D[BM25 retrieval]
    C --> E[Optional Ollama embeddings]
    E --> F[Hybrid retrieval]
    D --> G[Relevant passages]
    F --> G
    G --> H[Local Ollama model]
    H --> I[Answer with source context]
```

Indexing and lexical search work without an Ollama model. Model-powered answers and semantic retrieval require a local Ollama service and compatible models.

## What works today

- Index `.txt`, `.md`, `.markdown`, `.rst`, `.csv`, `.log`, `.html`, `.htm`, and `.docx` files into a local SQLite database.
- Optional PDF extraction with `pypdf` and DOCX extraction with `python-docx`.
- Search indexed passages with BM25 lexical retrieval or optional hybrid lexical + semantic ranking using local Ollama embeddings.
- Ask questions using a local Ollama model. The application rejects non-loopback Ollama URLs; cloud inference is not implemented.
- Discover and pull models through the local Ollama service.
- Generate and store embeddings in SQLite, then use them in hybrid search.
- Create validated SQLite backups and restore from validated backups.
- Re-index changed files without duplicating unchanged documents.
- List indexed sources and their indexing status.
- Remove a document and its chunks from the local index, or rebuild a directory and safely prune stale entries.
- Filter searches to one file or directory.
- Save local question-and-answer history in SQLite, with controls to view and clear it.
- Use the Tk desktop interface to index folders/files, inspect sources, rebuild an index, search, ask a local model, and view/clear conversation history.
- Run the automated test suite with Python's built-in `unittest` framework.

Lexical mode uses BM25. Optional hybrid mode combines BM25 with local Ollama embeddings; it is not a cloud or remote vector service. A remote/cloud provider, GPU performance certification, multi-conversation management and export, encrypted storage, and independent security certification are not implemented. Hybrid search depends on a compatible local Ollama embedding model; lexical search remains available without one. The Tk interface is an early functional desktop application, not a polished or platform-tested release.

## Requirements

- Python 3.10 or newer.
- Linux, macOS, or Windows for development; Linux is the primary product target, but distribution support is not yet certified.
- Ollama installed and running locally for model-powered answers. Indexing and search work without Ollama.

## Install from source

```bash
git clone https://github.com/xai-bjr/ZEPHYRON-AI.git
cd ZEPHYRON-AI
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

For a user-level Linux virtual environment and desktop-menu entry, see [docs/INSTALL_LINUX.md](docs/INSTALL_LINUX.md) and run `./scripts/install_linux.sh` from the repository root.

For the desktop interface, install Tkinter through your operating system's package manager if it is not already available. Then launch it with `zephyron gui`.

Install the optional document parsers:

```bash
# PDF and DOCX support
python -m pip install -e ".[pdf,office]"
```

HTML extraction uses Python's standard library and does not require an extra package.

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

## Quick start

Index a folder containing your documents:

```bash
zephyron ingest ~/Documents/knowledge
```

Search the local index without starting an AI model:

```bash
zephyron search "network security"

# Search only documents inside one folder
zephyron search "network security" --source ~/Documents/knowledge

# Rebuild a folder and remove stale entries from that folder's index scope
zephyron rebuild ~/Documents/knowledge
```

For model-powered answers, start Ollama in another terminal and pull a model that fits your hardware:

```bash
ollama serve
zephyron models
zephyron pull-model llama3.2:1b
zephyron pull-model nomic-embed-text
```

Then ask a question:

```bash
zephyron embed --model nomic-embed-text
zephyron search "how planets orbit stars" --semantic-model nomic-embed-text
zephyron ask "What do my notes say about network security?" --embedding-model nomic-embed-text
```

Start an interactive session:

```bash
zephyron chat
```

Inspect the local index:

```bash
zephyron status
zephyron sources
zephyron gui

# Remove one document from the index (the file itself is not deleted)
zephyron remove ~/Documents/knowledge/old-notes.md

# View or clear saved local conversation history
zephyron history
zephyron history --clear

# Create a consistent database backup
zephyron backup ~/Backups/zephyron.sqlite3

# Restore requires explicit confirmation; --yes skips the prompt
zephyron restore ~/Backups/zephyron.sqlite3
```

The default chat model can be changed with `ZEPHYRON_MODEL`, and the default embedding model can be set with `ZEPHYRON_EMBEDDING_MODEL`. The embedding model must be installed locally and vectors must be generated with `zephyron embed` before hybrid search. The local Ollama endpoint can be changed with `ZEPHYRON_OLLAMA_URL`, but it must remain a loopback address such as `http://127.0.0.1:11434`. The database is stored under `$XDG_DATA_HOME/zephyron/` or `~/.local/share/zephyron/` by default. Use `zephyron --database /path/to/knowledge.sqlite3 status` to select another database.

## Development

```bash
python -m unittest discover -s tests -v
```

Run the CLI from a source checkout without installing it:

```bash
PYTHONPATH=src python -m zephyron --help
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/SECURITY.md](docs/SECURITY.md), and [ROADMAP.md](ROADMAP.md).

Note: The database file is stored locally and is not encrypted. The Ollama endpoint must be a loopback address. Redirects are disabled, and responses are size-limited. Ask model-generated output should be reviewed against source passages.

## Privacy and safety boundaries

- The index and database are stored locally. The app does not include telemetry or a hosted API integration.
- Question answering sends retrieved passages to the Ollama endpoint on loopback. The app blocks public and LAN hosts in the Ollama URL setting.
- The SQLite database, saved conversation history, and stored embedding vectors are **not encrypted** by this prototype. Protect the operating-system account and data directory. Use `zephyron history --clear` when you want to erase the default saved conversation.
- Retrieved documents can contain misleading instructions. Zephyron tells the model to treat retrieved text as untrusted context, but prompt injection cannot be eliminated by a prompt alone.
- Do not use this alpha build as the sole control for confidential, regulated, medical, legal, or safety-critical decisions.

## Licensing

No software license has been added to this repository. Until the owner adds one, the source remains under the default copyright rules; do not assume permission to redistribute or use it commercially.
