# tests/

## Purpose

Test suite for zotero-download-md. pytest with asyncio support and coverage enforcement.

## Ownership

All test files live here. Naming convention: `test_*.py`.

## Local Contracts

- Async tests by default (`asyncio_mode = "auto"`)
- Coverage threshold: 80% (`--cov-fail-under=80`), measured against `src/`
- Ruff ignores: `S`, `ANN`, `ARG001`, `ARG002`, `SLF001`, `PLR2004`, `TRY003`, `EM101` in test files

## Work Guidance

- Keep tests independent; no cross-test state

## Verification

- `pytest` (runs with coverage)

## Child DOX Index

None.
