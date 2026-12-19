# Security policy and current limitations

## Current security posture

Zephyron 0.1.0 alpha is a local prototype, not a security-certified product.

- File indexing reads only paths explicitly passed to the CLI or files beneath the selected directory.
- The SQLite database is created in the current user's data directory by default.
- The Ollama client rejects remote hosts and accepts loopback endpoints only.
- No telemetry, hosted inference, or remote document upload is implemented in this version.
- The database is not encrypted. Filesystem and account permissions remain the user's responsibility.
- Document text is untrusted input. Prompt-injection attempts in indexed documents remain a risk when a model is used.

## Safe-use guidance

1. Index only folders you trust and are authorized to access.
2. Keep the database inside a user-owned directory with restrictive filesystem permissions.
3. Do not expose Ollama's listening port to an untrusted network.
4. Review source passages and citations instead of treating generated answers as authoritative.
5. Do not use this alpha for regulated or safety-critical workflows.

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository owner through the contact details on the GitHub profile and include the affected version, reproduction steps, and impact. Avoid including real private documents or credentials in a report.
