# Contributing

Thanks for helping improve Zephyron AI. The project is in an early alpha stage, so please keep changes small, testable, and honest about their current status.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

Install optional PDF and DOCX parsers with `python -m pip install -e ".[all-documents]"`. HTML extraction uses the standard library. Hybrid search and local model controls require an Ollama server and a locally installed embedding model.

## Before opening a pull request

- Add or update tests for behavior changes.
- Keep core dependencies optional or in the Python standard library where practical.
- Never introduce telemetry or remote inference without a documented design and explicit opt-in.
- Do not claim distro compatibility, performance, encryption, or security properties without repeatable evidence.
- Update the README and roadmap when user-visible behavior changes.

## Scope

Please open an issue before proposing large changes such as a desktop framework, a background daemon, cloud-provider integrations, or a new storage engine.
