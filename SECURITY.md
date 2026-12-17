# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 1.0.x | Yes |
| < 1.0 | No |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities in public issues.

Use GitHub's private vulnerability reporting on the repository's **Security → Report a vulnerability** page:

<https://github.com/reksastacode/Finance-Tracker/security/advisories/new>

Include:

- A short description of the issue and its impact.
- Steps to reproduce or a minimal proof of concept.
- Affected version or commit.
- Any suggested fix or mitigation.

Do not attach real financial records, database files, or encryption keys. Remove personal data from logs and screenshots.

## Data Protection Design

- Sensitive text fields are encrypted with Fernet (AES-128-CBC + HMAC-SHA256) using the `enc:v1:` marker.
- On Windows, the Fernet key is wrapped with the current user's DPAPI profile in `data/secrets/master.key.dpapi`.
- On non-Windows systems, the key falls back to a restricted local file.
- Passwords are hashed with PBKDF2-HMAC-SHA256 and per-user salts.
- Cache entries, backups (`.kmbak`), and receipt attachments are encrypted at rest.
- The `data/` directory is excluded from version control and must never be bundled into release artifacts.

A database file and its matching key file are a pair. Copying a database without its key, or copying a DPAPI key to another Windows account or machine, will make encrypted fields unreadable.

## Build and Distribution Notes

- Never ship `data/`, `master.key.dpapi`, `env/`, or local configuration in installers.
- Test installers on a clean machine or virtual machine.
- If a packaging tool itself imports `tkinter`, bundle its complete Tcl/Tk runtime from an official python.org installation, not from a mixed Anaconda environment.
