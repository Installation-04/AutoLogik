# Contributing

Thanks for helping. AutoLogik is a small project; small, focused pull requests are the easiest to review.

## Most useful contributions

1. **Real-world import results.** The L5X, SCL and PLCopen files are written from public documentation and have **not** been validated in the vendor software yet. If an import fails in Studio 5000, TIA Portal or Machine Expert, open an issue with:
   - the software and version (for example Studio 5000 v32, TIA Portal V18, Machine Expert V2.2),
   - the exact error message,
   - a small reference export from your software (a program with one routine, one AOI, one FBD sheet), with anything confidential removed.
2. Bug reports with the steps to reproduce.
3. Code: new instructions or blocks in the exporters, better static checks, UI improvements.

## Development setup

```bash
pip install -r requirements-dev.txt
python -m pytest                              # backend tests (no network, no AI provider needed)
cd frontend && npm ci && npm run dev          # UI with hot reload; run the API in another shell:
python -m uvicorn backend.main:app --port 8000
```

Before opening a pull request, run `python -m pytest`, `npx tsc --noEmit` and `npm run build` (in `frontend/`). CI runs the same checks on Python 3.10, 3.12 and 3.13.

## Layout

- `backend/plc/`: intermediate representation (`ir.py`), ladder/FBD parsers, validation, analysis, and one exporter per vendor.
- `backend/ai/`: provider clients, prompts, generation with auto-repair, review.
- `frontend/src/`: React views and components. The UI text is in French.

## Principles

- The AI produces a neutral JSON representation; **deterministic exporters** write the vendor files. Please keep it that way.
- A generated or imported file that cannot be represented faithfully should produce a clear warning or error, never silent garbage.
- Tests accompany behaviour changes. Exporter tests should assert on the produced structure, not only that something was produced.

## License

By contributing you agree that your contributions are licensed under the GNU Affero General Public License v3.0 (see `LICENSE`).
