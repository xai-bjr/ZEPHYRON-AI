# Security policy and current limitations

## Current security posture

Zephyron 0.4.0 alpha is a local prototype with a basic Tkinter desktop interface.

- File indexing reads paths explicitly passed to the CLI or selected in the desktop app.
- Individual source files are limited to 25 MiB; directory ingestion skips symbolic links.
- HTML extraction ignores script, style, noscript, and SVG content.
- The SQLite database stores source metadata, extracted passages, and local conversation history.
- The database and saved chat history are not encrypted.
- The Ollama client rejects remote hosts, accepts loopback endpoints only, disables HTTP redirects, applies a bounded timeout, and caps response size.
- Desktop indexing and model requests run in worker threads; each worker opens its own SQLite connection.
- No telemetry, hosted inference, or remote document upload is implemented.
- Document text is untrusted input. Prompt-injection attempts in indexed documents remain a risk when a model is used.

These controls are defence-in-depth for this prototype, not a security guarantee. Localhost services, the operating system, dependencies, the model runtime, and model output remain outside a complete application security boundary.

## Safe-use guidance

1. Index only folders you trust and are authorized to access.
2. Keep the database inside a user-owned directory with restrictive filesystem permissions.
3. Do not expose Ollama's listening port to an untrusted network.
4. Use `zephyron history --clear` to erase the default saved conversation when it is no longer needed.
5. Review source passages and citations instead of treating generated answers as authoritative.
6. Do not use this alpha for regulated or safety-critical workflows.

## Reporting a vulnerability

Please do not publish exploitable details in a public issue. Contact the repository owner through the contact details on the GitHub profile and include the affected version, reproduction steps, and impact. Avoid including real private documents or credentials in a report.
