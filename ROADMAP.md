# Zephyron AI roadmap

Roadmap items describe intended work, not shipped functionality. Priorities may change after testing on the target Linux hardware.

## Milestone 0.1 — CLI foundation

- [x] Python package and command-line interface
- [x] Local SQLite document index
- [x] File hashing and safe re-indexing
- [x] Local full-text retrieval with fallback
- [x] Loopback-only Ollama integration
- [x] Initial automated tests and CI workflow
- [ ] Test on the primary antiX target and record exact results

## Milestone 0.2 — ingestion and retrieval quality

- [ ] Add robust PDF fixtures and extraction tests
- [ ] Add DOCX and HTML ingestion as optional extras
- [ ] Improve chunking for headings, tables, and page boundaries
- [ ] Add filters, document removal, and index rebuild commands
- [ ] Add retrieval evaluation fixtures and quality measurements

## Milestone 0.3 — desktop experience

- [ ] Design a lightweight desktop UI after validating the CLI workflow
- [ ] Add document-library and indexing progress views
- [ ] Add conversation history with explicit local retention controls
- [ ] Add accessible keyboard navigation and packaging tests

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
