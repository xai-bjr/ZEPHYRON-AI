# Zephyron AI roadmap

This roadmap distinguishes implemented software from work that requires real-device or independent review. A successful CI run does not certify a Linux distribution, hardware configuration, or security posture.

## Milestone 0.1 — CLI foundation

- [x] Python package and command-line interface
- [x] Local SQLite document index
- [x] File hashing and safe re-indexing
- [x] Initial local lexical retrieval
- [x] Loopback-only Ollama integration
- [x] Initial automated tests and CI workflow

## Milestone 0.2 — reliable local knowledge base

- [x] BM25-weighted lexical ranking
- [x] List indexed sources and show missing source files
- [x] Remove a document and its chunks from the index
- [x] Disable Ollama HTTP redirects and bound request/response handling
- [x] PDF, DOCX, and HTML extraction
- [x] Paragraph-aware chunking
- [x] File/directory search filters and safe index rebuild
- [x] Retrieval-quality regression evaluation

## Milestone 0.3 — desktop experience

- [x] Tkinter desktop window
- [x] Index folders and individual files
- [x] Browse/remove sources and rebuild a selected folder
- [x] Search passages and ask the local Ollama model
- [x] Persistent local conversation history with clear control
- [x] Model discovery, model pull, and optional embedding controls in the desktop UI
- [ ] Full accessibility and keyboard-navigation review
- [ ] End-user usability testing on supported Linux desktops

## Milestone 0.4 — local AI and data safety

- [x] Ollama embedding API integration
- [x] Store per-chunk vectors locally in SQLite
- [x] Hybrid BM25 + cosine-similarity retrieval
- [x] Detect missing or dimension-mismatched vectors
- [x] Local model listing and pull commands
- [x] SQLite online backup and validated restore
- [x] Restore schema migration for older backups
- [x] Regression tests for embeddings, model APIs, and backup/restore

## Milestone 0.5 — packaging and release engineering

- [x] User-level Linux installer and desktop-menu entry
- [x] Safe uninstaller that preserves the knowledge database
- [x] Python source and wheel build checks
- [x] Release workflow for tagged GitHub releases
- [x] Installation and operational documentation
- [x] Test installer, desktop entry, and data-preserving uninstaller in isolated Linux CI environment
- [ ] Test installer and desktop entry on the user's actual Linux desktop
- [x] Verify sdist/wheel installation in clean Python virtual environments

## Release gates — must be completed on real systems

- [ ] Confirm startup, indexing, hybrid retrieval, model pull, backup and restore on target Linux hardware
- [ ] Measure RAM, CPU, disk use, and indexing time with representative libraries
- [ ] Validate one supported Linux distribution and its package versions
- [ ] Review SQLite backup recovery and user-data permissions
- [ ] Independent security review before handling sensitive documents
- [ ] Add a license after the project owner chooses intended usage and redistribution terms

The first-release code and automated packaging gates are complete and CI-verified. Production readiness is still pending the actual target desktop/hardware, supported-distribution validation, performance measurements, and independent security review. Cloud inference, remote sync, encryption at rest, and enterprise/compliance claims remain out of scope.
