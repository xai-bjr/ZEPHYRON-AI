# Changelog

## 0.5.0 — 2026-12-19

- Added local Ollama model discovery and model-pull workflows.
- Added optional embedding generation and float32 vector storage in SQLite.
- Added hybrid BM25 + cosine-similarity retrieval with checks for missing and mismatched vectors.
- Added model selection, model refresh, model download, and embedding actions to the desktop interface.
- Added consistent SQLite online backups and validated restore with schema migration for older backups.
- Added a user-level Linux installer, desktop-menu launcher, and data-preserving uninstaller.
- Added source/wheel build checks, clean-environment install tests, Linux installer/uninstaller integration tests, and a tagged GitHub release workflow.
- Corrected shell-variable expansion in the user-level Linux install scripts.
- Expanded tests for local Ollama model APIs, hybrid ranking, and backup/restore.

This alpha has not been certified on a physical Linux desktop or independently security-reviewed. The database and saved data are not encrypted.
