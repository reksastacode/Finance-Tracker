<div align="center">

# FinTrack

**Personal finance, calmly organized.**

A local-first desktop finance tracker built with Python, PySide6, and an event-driven MVVM architecture.

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/PySide6-6.11-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Platform](https://img.shields.io/badge/Windows-first-0078D6?style=for-the-badge&logo=windows&logoColor=white)](#data--privacy)
[![License](https://img.shields.io/badge/License-MIT-2ea44f?style=for-the-badge)](LICENSE)
[![CI](https://github.com/reksastacode/Finance-Tracker/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/reksastacode/Finance-Tracker/actions/workflows/ci.yml)

</div>

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="FinTrack dashboard with KPI cards, savings goal previews, income chart, and transaction calendar" width="900">
</p>

FinTrack is a desktop personal finance application for recording income and expenses, managing categories, reviewing transaction history, and tracking savings goals. Everything is stored locally in SQLite, with sensitive fields encrypted at rest.

---

## Table of Contents

- [Why FinTrack](#why-fintrack)
- [Screenshots](#screenshots)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Getting Started](#getting-started)
- [Testing](#testing)
- [Data & Privacy](#data--privacy)
- [Build & Distribution](#build--distribution)
- [Project Structure](#project-structure)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Why FinTrack

- **Local-first by design** — no account, no cloud, no telemetry. Your data stays in a local SQLite database.
- **Fast, reactive desktop UI** — PySide6 widgets with Signals & Slots, Qt animations, and background workers that keep the interface responsive.
- **Private by default** — sensitive fields are encrypted with Fernet; the encryption key is wrapped with Windows DPAPI on Windows.
- **Complete CRUD workflow** — forms, category grids, filterable history tables, and goal allocations all persist immediately.
- **Built to be maintained** — clear MVVM boundaries, an event bus, isolated storage services, and a test suite covering UI and persistence behavior.

---

## Screenshots

| Transaction History | Savings Goals | Input Transaction |
| :---: | :---: | :---: |
| ![History](docs/screenshots/history.png) | ![Goals](docs/screenshots/target.png) | ![Input](docs/screenshots/transaction.png) |

---

## Features

### Dashboard
- Live KPI cards: current balance, total income, total expenses, and total saved toward goals.
- Multi-series income / expense / goal chart with period filters (**This Week**, **This Month**, **This Year**).
- Interactive monthly calendar with daily transaction tags.
- Quick previews of savings goals and recent activity.

### Transactions
- Income, expense, and goal-allocation records in one form.
- Instant `Rp` currency formatting and live `0/100` character counter.
- Categories loaded dynamically from the selected transaction type.
- Optional encrypted receipt attachments (PNG, JPG, WEBP, GIF, BMP, PDF, TXT) with a configurable size limit.

### Categories
- Separate tabs for expense and income categories.
- Add, edit, and delete from a card grid with two-step delete confirmation.
- Audit-trail tooltips on every category card.

### History
- Search plus filters for transaction type, category, and date range.
- Paginated table processed in a background `QThread` (50 rows per page, configurable).
- Running balance (`Saldo Setelah`) calculated in chronological order.
- CSV export and audit-trail tooltips for each row.

### Savings Goals
- Track target amount, collected amount, remaining amount, and progress percentage.
- Priority badges (**High**, **Medium**, **Low**) and sorting controls.
- Atomic **Fill Goal / Save** allocation that creates a linked transaction.

### Settings & Reliability
- Configurable page size, chart period, cache TTL, attachment limit, backups, and encryption toggle.
- Encrypted backups (`.kmbak`) and automatic pre-migration backups.
- Optional PIN lock, global error dialog, structured logs, and input validation.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.13 |
| UI | PySide6 6.11 (Qt 6 for Python), custom QSS theme, QPainter widgets |
| Architecture | Model-View-ViewModel (MVVM) + publish-subscribe event bus |
| Concurrency | Qt Signals & Slots, `QThread`, `QRunnable` / `QThreadPool` |
| Storage | SQLite 3 with WAL mode, SQL triggers, and performance indexes |
| Security | `cryptography` Fernet, Windows DPAPI key wrapping, PBKDF2 password hashing |
| Packaging | PyInstaller-based bundlers (tested with NativePack Studio) |
| Testing | `unittest`, offscreen Qt smoke tests |

Runtime dependencies are pinned in [`requirements.txt`](requirements.txt):

```txt
PySide6==6.11.2
cryptography==48.0.0
```

---

## Architecture

```mermaid
flowchart TB
    V["Views<br/>PySide6 widgets & QPainter components"] -->|Signals & Slots| VM["ViewModels<br/>UI state, commands, formatting"]
    VM --> EB["Event Bus<br/>decoupled notifications"]
    VM --> DS["DataStore<br/>write-through cache"]
    VM --> W["Background Workers<br/>QThread / QThreadPool"]
    DS --> DB[("SQLite 3<br/>WAL · triggers · indexes")]
    DS --> ST["Local Storage<br/>config · cache · backups · attachments"]
    ST --> CR["CryptoService<br/>Fernet + Windows DPAPI"]
```

- **View** (`src/views/`) owns layout, styling, and animations only.
- **ViewModel** (`src/viewmodels/`) exposes state, commands, and formatted values.
- **Model & DataStore** (`src/database/`, `src/core/`) handle entities, caching, and persistence.
- **Storage services** (`src/storage/`) centralize paths, configuration, encryption, backups, caching, and attachments.

For the full architecture notes, database schema, concurrency model, and development timeline, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Getting Started

### Prerequisites

- Python **3.13** (with Tcl/Tk support; required by some packaging tools)
- Windows 10/11 for the full DPAPI-protected key experience (other platforms fall back to a local key file)
- `pip` and the Python launcher (`py`)

### Install & Run

```powershell
git clone https://github.com/reksastacode/Finance-Tracker.git
cd Finance-Tracker

py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
py -3.13 -m pip install --upgrade pip
py -3.13 -m pip install -r requirements.txt

py -3.13 main.py
```

Or use the included launcher:

```powershell
.\run.bat
```

```powershell
.\run.ps1
```

### Useful Tools

```powershell
# Inspect the local SQLite database from the terminal
py -3.13 tools/inspect_database.py

# Reset transactions and goals, keeping category templates
py -3.13 tools/reset_database.py --clean

# Restore the 2,000-transaction demo dataset for presentations
py -3.13 tools/reset_database.py --demo
```

---

## Testing

The test suite covers CRUD persistence, storage services, encryption and backups, concurrency workers, error handling, and offscreen UI smoke checks.

```powershell
py -3.13 -m unittest discover -s tests -q
```

Current suite: **72 tests passing**. UI tests run with `QT_QPA_PLATFORM=offscreen`, so no display is required. GitHub Actions runs the same suite on Windows for every push and pull request.

---

## Data & Privacy

Application data lives in the `data/` directory by default:

```text
data/
├── keuangan_mandiri.db     # SQLite database (encrypted fields)
├── config.json             # Non-secret preferences
├── attachments/            # Encrypted receipt attachments
├── backups/                # Encrypted .kmbak backup archives
├── cache/                  # Encrypted cache
├── logs/                   # Application logs
└── secrets/
    └── master.key.dpapi    # Fernet key wrapped by Windows DPAPI
```

- `data/` and `secrets/` are **ignored by Git** and must never be committed, bundled, or shared.
- On Windows, `master.key.dpapi` is tied to the current Windows user profile and machine. A database and its key file form a pair: back them up together and restore them together.
- Plaintext values in older rows are migrated automatically on first run with encryption enabled.
- The data directory can be relocated with the `KEUANGAN_MANDIRI_DATA_DIR` environment variable (legacy internal name).

---

## Build & Distribution

FinTrack can be packaged as a Windows desktop executable with PyInstaller-based tools such as NativePack Studio.

Keep these rules when building an installer:

- **Include** `assets/` (SVG icons, fonts, theme resources).
- **Exclude** `data/`, `env/`, `.venv/`, and `master.key.dpapi` from the bundle.
- Test the installer on a clean machine or VM without Python installed.
- If the installer framework itself imports `tkinter`, bundle a complete Tcl/Tk runtime (`_tkinter.pyd`, `tcl86t.dll`, `tk86t.dll`, `tcl/tcl8.6/`, `tcl/tk8.6/`) from the same official Python installation used for the build.
- Do not mix environments created from Anaconda and python.org; verify `sys.base_prefix` before packaging.

> **Note:** `master.key.dpapi` is machine/user-bound. Copying only `keuangan_mandiri.db` to another machine will make encrypted fields unreadable. Keep database and key together.

---

## Project Structure

```text
.
├── .github/
│   ├── ISSUE_TEMPLATE/          # Bug report and feature request forms
│   ├── workflows/ci.yml         # Windows CI: install, compile, test
│   └── pull_request_template.md
├── assets/                      # FinTrack icons, SVG assets, Plus Jakarta Sans fonts
├── docs/
│   ├── ARCHITECTURE.md          # Full architecture and development documentation
│   └── screenshots/             # UI screenshots used in this README
├── src/
│   ├── core/                    # Constants, event bus, assets, workers, validation, auth
│   ├── database/                # DatabaseManager, schema, models, migrations
│   ├── storage/                 # Paths, config, cache, crypto, backups, attachments
│   ├── viewmodels/              # MVVM view models for every page
│   └── views/
│       ├── components/          # Sidebar, header, cards, dialogs, toast, charts, calendar
│       ├── pages/               # Dashboard, Input Transaksi, Kategori, Riwayat, Target
│       ├── main_window.py       # Window shell and page switching
│       └── styles.py            # Global QSS stylesheet
├── tests/                       # Unit, storage, security, concurrency, and UI tests
├── tools/                       # Database utilities, stress tests, dev helpers
├── main.py                      # Application entry point
├── requirements.txt             # Pinned runtime dependencies
├── run.bat / run.ps1            # Windows launchers
├── CONTRIBUTING.md
├── SECURITY.md
├── CHANGELOG.md
├── CODE_OF_CONDUCT.md
└── LICENSE
```

---

## Roadmap

- [x] Dashboard KPIs, multi-series chart, and transaction calendar
- [x] Transaction, category, history, and savings goal CRUD
- [x] SQLite WAL persistence with audit triggers and encrypted backups
- [x] Fernet encryption with DPAPI-protected keys and optional PIN lock
- [x] Background workers, cache invalidation, and offscreen UI tests
- [ ] Recurring transactions and monthly budget limits
- [ ] PDF financial report export
- [ ] Portable data folder selection in Settings

---

## Contributing

Contributions, bug reports, and feature ideas are welcome. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) for setup, coding conventions, and the pull request checklist. For security issues, follow [`SECURITY.md`](SECURITY.md) instead of opening a public issue.

---

## License

FinTrack is released under the [MIT License](LICENSE).

Plus Jakarta Sans is distributed under the SIL Open Font License; see [`assets/fonts/OFL.txt`](assets/fonts/OFL.txt).

<p align="center">Built with Python and Qt — for calmer money decisions.</p>
