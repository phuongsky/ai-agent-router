# Contributing

1. Open an issue describing the bug or feature.
2. Keep core routing logic IDE-independent.
3. Put IDE-specific configuration only under `adapters/<ide>/`.
4. Add tests for classification, path safety, duplicate handling, and persistence.
5. Run the checks below before submitting a pull request.
6. Do not add telemetry, network calls, or automatic Git operations without an explicit
   design discussion and opt-in.

## Development setup

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q && ruff check .
```

On Windows, `scripts/install-windows.ps1` creates the venv and installs the dev extras.
Usage guide: [docs/usage.md](docs/usage.md). Adapter setup: [adapters/README.md](adapters/README.md).
