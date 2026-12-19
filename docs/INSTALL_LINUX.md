# Linux installation

Zephyron targets Linux first. The installer creates a user-local Python virtual environment and a desktop launcher; it does not run as root and does not install a system service.

## Requirements

- Python 3.10 or newer
- A graphical session and the operating system's Tkinter package for the desktop interface
- Ollama installed separately for local model answers and optional semantic retrieval

## Install from a source checkout

From the repository root:

```bash
chmod +x scripts/install_linux.sh
./scripts/install_linux.sh
```

The script installs the package and optional PDF/DOCX parsers under `$XDG_DATA_HOME/zephyron/runtime` (or `~/.local/share/zephyron/runtime`) and creates a desktop entry for the current user. It does not delete or replace an existing knowledge database.

## Remove the launcher

```bash
./scripts/uninstall_linux.sh
```

To also remove the installed virtual environment:

```bash
./scripts/uninstall_linux.sh --remove-runtime
```

The uninstall script intentionally preserves `knowledge.sqlite3`, backups, and all other user data.

## Ollama models

Install/start Ollama using its official instructions, then:

```bash
zephyron models
zephyron pull-model llama3.2:1b
zephyron pull-model nomic-embed-text
```

Use the chat model for answering. The embedding model is separate and optional. Model downloads require internet access; indexing, lexical search, and backup/restore do not.
