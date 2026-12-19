# Security policy and current limitations

## Current security posture

Zephyron 0.3.0 alpha is a local prototype with a basic Tkinter desktop interface.

- File indexing reads paths explicitly passed to the CLI or selected in the desktop app.
- Individual source files are limited to 25 MiB; directory ingestion skips symbolic links.
- The SQLite database is created in the current user's data directory by default.
- The Ollama client rejects remote hosts and accepts loopback endpoints only.
- HTTP redirects are disabled so a loopback request cannot silently be redirected to another host.
- Ollama requests have a bounded timeout and response-size limit.
- Desktop indexing and model requests run in worker threads; each worker opens its own SQLite connection.
- No telemetry, hosted inference, or remote document upload is implemented.
- The database is not encrypted. Filesystem and account permissions remain the user's responsibility.
- Document text is untrusted input. Prompt-injection attempts in indexed documents remain a risk when a model is used.

These controls are defence-in-depth for this prototype, not a security guarantee. Localhost services, the operating system, dependencies, the model runtime, and model output remain outside a complete application security boundary.

## Safe-use guidance

1. Index only folders you trust and are authorized to access.
2. Keep the database inside a user-owned directory with restrictive filesystem permissions.
3. Do not expose Ollama's listening port to an untrusted network.
4. Review source passages and citations instead of treating generated answers as authoritative.
5. Do not use this alpha for regulated or safety-critical workflows.

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository owner through the contact details on the GitHub profile and include the affected version, reproduction steps, and impact. Avoid including real private documents or credentials in a report.
