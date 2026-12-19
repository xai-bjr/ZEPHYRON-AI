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
- [ ] Add reproducible PDF fixtures and extraction tests
- [ ] Add DOCX and HTML ingestion as optional extras
- [ ] Improve chunking for headings, tables, and page boundaries
- [ ] Add metadata filters and an index rebuild command
- [ ] Add retrieval evaluation fixtures and quality measurements

## Milestone 0.3 — desktop experience (in progress)

- [x] Basic Tkinter desktop window
- [x] Index folders and individual files from the desktop
- [x] Browse and remove indexed sources
- [x] Search passages and ask the local Ollama model
- [ ] Add conversation history with explicit local retention controls
- [ ] Improve accessibility, keyboard navigation, and error presentation
- [ ] Add automated GUI interaction tests and usability review

## Milestone 0.4 — deployment and platform validation

- [ ] Create a reproducible installation method
- [ ] Test on antiX and selected Debian/Void environments
- [ ] Validate sysvinit/runit/OpenRC behavior before claiming support
- [ ] Measure idle memory, indexing performance, and model resource use
- [ ] Publish reproducible test reports and release artifacts

## Later research

- [ ] Optional local embeddings and vector retrieval
- [ ] Hybrid lexical + semantic retrieval and reranking
- [ ] Backup, migration, and deletion controls
- [ ] Threat model and independent security review

Cloud inference, remote sync, encryption at rest, enterprise controls, and compliance claims are not part of the current implementation. They require explicit architecture and security decisions before development.
