# Contributing to FinTrack

Thanks for considering a contribution. Bug reports, documentation fixes, tests, and focused improvements are welcome.

## Development Setup

```powershell
git clone https://github.com/reksastacode/Finance-Tracker.git
cd Finance-Tracker

py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3.13 -m pip install --upgrade pip
py -3.13 -m pip install -r requirements.txt
```

Run the application:

```powershell
py -3.13 main.py
```

Run the test suite before opening a pull request:

```powershell
py -3.13 -m unittest discover -s tests -q
```

## Coding Guidelines

- Keep **View** code (`src/views/`) focused on layout, styling, and animations.
- Put UI state, commands, formatting, and validation coordination in **ViewModels** (`src/viewmodels/`).
- Keep persistence and schema logic in `src/database/`; keep file, config, cache, backup, and encryption services in `src/storage/`.
- Never block the GUI thread with database scans or file I/O; use workers from `src/core/workers.py` where appropriate.
- Encrypt sensitive text through `DatabaseManager` / `CryptoService` rather than writing plaintext columns.
- Add or update tests for bug fixes and new behavior.
- Match the existing style and naming. Avoid unrelated refactors in feature pull requests.

## Commit Messages

Use concise, conventional-style subjects:

```text
feat(ui): add budget progress card
fix(storage): handle unreadable backup archive
docs(readme): document encrypted backups
test(history): cover pagination edge cases
```

## Pull Request Checklist

1. Explain the problem and the chosen solution.
2. Link related issues when available.
3. Confirm the full test suite passes locally.
4. Include a screenshot for visible UI changes.
5. Confirm no personal data, `data/` folder, database, key file, or build artifact is committed.
6. Update `CHANGELOG.md` for user-visible changes.

## Security

Do not open a public issue for vulnerabilities. Follow [SECURITY.md](SECURITY.md).

## License

By contributing, you agree that your contributions are licensed under the repository's [MIT License](LICENSE).
