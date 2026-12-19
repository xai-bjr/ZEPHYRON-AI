# Security policy and current limitations

## Current security posture

Zephyron 0.5.0 alpha is local-first prototype software, not a security-certified product.

- Source files are selected explicitly or found beneath a selected directory; directory ingestion skips symbolic links and each file is capped at 25 MiB.
- The SQLite database stores extracted text, file hashes, local conversation history, and optional embedding vectors.
- Ollama URLs must point to loopback. Redirects are disabled; requests have bounded timeouts and response-size limits.
- Model discovery, model pulls, chat, and embedding generation communicate with the loopback Ollama service.
- SQLite backups use the online backup API and are checked with PRAGMA quick_check. Restore validates the source before replacement and requires explicit CLI confirmation by default.
- Linux installation runs as the current user and does not require root.
- The database, conversation history, and embedding vectors are not encrypted.
- Retrieved document content is untrusted. Prompt-injection attempts inside documents remain possible.

These safeguards reduce common risks but do not guarantee security. Localhost services, operating-system access, package dependencies, Ollama, model behavior, and the underlying hardware remain outside a complete application security boundary.

## Safe-use guidance

1. Index only documents you are authorized to access.
2. Protect the user account and database directory with operating-system permissions.
3. Do not expose Ollama's listener to untrusted networks.
4. Back up the database before major migrations or restore operations.
5. Review generated answers against the cited source passages.
6. Do not use this alpha as the sole control for regulated, confidential, or safety-critical workflows.

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository owner through the contact details on the GitHub profile and include the affected version, reproduction steps, and impact. Avoid including private documents, model files, or credentials in a report.
