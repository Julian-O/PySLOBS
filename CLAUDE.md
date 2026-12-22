# PySLOBS

An asyncio Python wrapper for the Streamlabs Desktop (formerly StreamLabs OBS)
WebSocket API. It's published on PyPI as `PySLOBS`. The user-facing docs are
`README.md`, and test coverage is tracked in `PROGRESS.md`.

Read `ARCHITECTURE.md` before exploring the code. Check `BACKLOG.md` before
starting a feature.

## Credentials: never read
- `pyslobs.ini` and `.pyslobs`, in the repo root or the home directory. They
  hold the API token.
- `tests/token.txt`

## Dependencies
- `websocket-client` (third party). None of the dependencies are my own
  projects.

## Dev setup
- Virtualenv: `D:\Stores\Caches\virtualenv\PySLOBS3_14` (Python 3.14).
  Claude can call its tools directly, e.g. `...\Scripts\python.exe`,
  `...\Scripts\black.exe`.
- Set up from CMD, because PowerShell's execution policy blocks
  `Activate.ps1`: activate with `Scripts\activate.bat`, then
  `python -m pip install -e . --group dev` from the repo root.
- Packaging is in `pyproject.toml` (no `setup.py`). The `dev` dependency
  group adds `black` and `build`; it isn't published, so production
  installs don't get it.
- Releases are built with `python -m build` (a PyCharm shortcut).

## Streamlabs source (for cross-referencing)
- Shallow clone at `D:\Users\Julian\Documents\GitHub\streamlabs-desktop`.
  The external API is in `app/services/api/external-api/`.
- Reviewed at Streamlabs commit `2eaae0c` (2026-12-18). When pulling a
  newer version, diff that folder against this commit to see what changed.
- The user's TypeScript is limited: explain any excerpt in Python terms.

## Running things
- Python 3.10 or later. Uses `X | None` syntax, not `Optional`.
- Everything in `tests/live/` and `examples/` connects to a live Streamlabs
  Desktop. Ask before running any of it. The read-write exercises change the
  configuration. The destructive ones **go live on stream**.
- Offline unit tests are in `tests/unit/`. Run them with `python -m pytest`
  from the repo root (pyproject.toml limits pytest to `tests/unit/`). They
  are safe to run without asking. `tests/unit/fakes.py` provides a fake
  Streamlabs Desktop.

## Conventions
- The public API uses PEP 8 names. camelCase from the JS API becomes
  snake_case, and names that clash with Python reserved words or builtins get
  a trailing `_` (`id_`, `type_`, `async_`).
- Services and classes mirror the Streamlabs API docs one-to-one. Python
  service class names must match the JS resource names exactly, because they
  are used as the `resource_id`.
- Where behaviour differs from the published API docs, add a comment at that
  spot. If users will notice it, also add a note to the README's "Special
  cases" section.
- New public names must be exported from `pyslobs/__init__.py` and added to
  `__all__`.
- The README is the user documentation. Every change checks whether it
  affects the README and updates it in the same commit.
- Every user-visible change (fix, feature, behaviour change) adds a line
  under "Unreleased" in `CHANGELOG.md`, in the same commit as the change.
- Every bug fix adds a unit test that fails before the fix and passes
  after it, where the bug can be reproduced offline.
- When the version in `pyproject.toml` changes, also check the "tested on"
  versions in the README.
