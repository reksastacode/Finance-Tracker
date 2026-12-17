# Changelog

All notable changes to FinTrack are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Repository documentation: CI workflow, contribution guide, security policy, issue and pull request templates.

## [1.0.0] - 2026-12-17

### Added

- Dashboard with live KPI cards, income/expense/goal chart, interactive monthly calendar, goal previews, and recent activity.
- Transaction input form with instant rupiah formatting, dynamic categories, character counter, and encrypted receipt attachments.
- Category management with separate income/expense tabs and two-step delete confirmation.
- Transaction history with multi-criteria filters, background worker pagination, running balances, audit tooltips, and CSV export.
- Savings goals with priority badges, progress tracking, and atomic fund allocation from available balance.
- SQLite 3 persistence in WAL mode with triggers, indexes, schema migrations, and automatic seeding.
- Local storage services: centralized paths, versioned JSON config, TTL cache, encrypted backups (`.kmbak`), and encrypted attachments.
- Security layer: Fernet encryption for sensitive fields, Windows DPAPI key wrapping, PBKDF2 password hashing, optional PIN lock, input validation, and global error dialog.
- Offscreen UI smoke tests and unit tests for storage, encryption, backups, concurrency workers, persistence, and security behavior.
- MIT license, pinned runtime requirements, and Windows launchers.

### Changed

- Rebranded the application UI and window identity to **FinTrack**.
- Reworked dashboard layout, chart spacing, and month label rendering.
- Added expandable icon-rail sidebar behavior.
- Replaced opaque summary icon backgrounds with transparent semantic SVG icons.

### Fixed

- Dashboard chart period now stays synchronized with the saved preference on startup.
- Transaction type, dashboard, history, and target icons no longer render as solid squares in Qt.
- Legacy icon restored specifically for the **Total Target Keuangan** card.
- Dialog, card, calendar, toast, history pagination, and database migration issues.
- Cropped button text and dashboard summary alignment.

### Security

- Added Unicode sanitization and hardened input validation.
- Added two-step delete confirmation for destructive actions.
- Resolved medium-severity findings from the project security review.

[Unreleased]: https://github.com/reksastacode/Finance-Tracker/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/reksastacode/Finance-Tracker/releases/tag/v1.0.0
