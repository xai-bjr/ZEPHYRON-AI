# Zephyron AI roadmap

Roadmap items describe intended work, not shipped functionality. Priorities may change after testing on the target Linux hardware.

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
- [x] Add tests for ranking, source management, and redirect blocking
- [x] Add PDF extraction regression tests
- [x] Add DOCX and HTML ingestion
- [x] Prefer paragraph boundaries during chunking
- [x] Add file/directory search filters and safe index rebuild
- [x] Add deterministic retrieval-quality regression evaluation

## Milestone 0.3 — desktop experience

- [x] Basic Tkinter desktop window
- [x] Index folders and individual files from the desktop
- [x] Browse and remove indexed sources
- [x] Search passages and ask the local Ollama model
- [x] Store conversation history locally with an explicit clear control
- [ ] Improve accessibility, keyboard navigation, and error presentation
- [ ] Add automated GUI interaction tests and usability review

## Milestone 0.4 — reliable beta preparation (in progress)

- [x] Optional dependency groups for PDF and DOCX support
- [x] CI installs optional parsers and runs extraction/retrieval tests
- [ ] Create a reproducible installation method and desktop launcher
- [ ] Test on the actual target Linux machine
- [ ] Validate antiX and selected Debian/Void environments
- [ ] Measure memory use and indexing performance
- [ ] Publish reproducible test reports and release artifacts
- [ ] Backup and migration workflow for the local database
- [ ] Complete a threat model and deeper security review

## Later research

- [ ] Optional local embeddings and vector retrieval
- [ ] Hybrid lexical + semantic retrieval and reranking
- [ ] Advanced model management and availability checks
- [ ] Multi-conversation management and export controls
- [ ] Independent security review

Cloud inference, remote sync, encryption at rest, enterprise controls, and compliance claims are not part of the current implementation. They require explicit architecture and security decisions before development.
