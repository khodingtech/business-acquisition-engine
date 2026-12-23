# Day 1 · Foundation verification

Development milestone 0.1.1. The original baseline was f5f31d0. The Windows [verification of b257571](https://github.com/khodingtech/business-acquisition-engine/actions/runs/51338831909) passed including start.ps1, installation, browser restart and first-run database creation. The local 0.1.1 suite passed 18 pytest cases and the production build. See TESTING.md for benchmark methodology. The release tag requires fresh Windows CI. Budget R0. Deadline 1 January 2027.

## Evidence

- Confirmed origin/main and HEAD at the reported SHA before editing. Checked the 42 tracked files, manifests, locks, scripts, migration, code, tests and documentation.
- [GitHub Actions run 51336504386](https://github.com/khodingtech/business-acquisition-engine/actions/runs/51336504386) succeeded for the original push. The windows-latest job passed install.ps1, pytest, Playwright installation and tests/browser.py. That workflow launched Python directly. It did not run start.ps1 or the current changes.
- Linux environment used Python 3.12, Node 24 and system Chromium. uv lock --check, uv sync --locked, uv pip check, npm ci --engine-strict, npm ls and the TypeScript/Vite production build passed. No mandatory paid dependency, hosted account, inference service or subscription identified. Initial package downloads require internet.
- 17 pytest cases passed. All 19 JSON and PDF routes were exercised, including logged-out checks for the 17 protected routes. Verified fresh creation, repeated migration to revision 001, WAL, foreign keys, integrity, lock timeout, rollback protections, backup and restoration. The Starlette TestClient emitted one httpx deprecation warning.
- Chromium ran FastAPI with the built frontend twice using the same temporary SQLite database. Verified setup, sign-in/out, empty states, themes, all four dashboard counters and stage chart, CSV/JSON preview, duplicate handling, pagination, search, CRM changes, blocked private URL, score, proposal and quotation downloads, outreach and invoice saves, partial payment, cancellation, reminder execution and refresh. After restart the stage, note, invoice and payment total persisted.
- Reproduced an HTTPX TypeError with the earlier website check. Verified the fix with a mocked network transport while retaining real request construction and checking the host and SNI. No live third-party website, message or financial transfer was used.
- npm audit reported zero known vulnerabilities. detect-secrets flagged only the intentionally invalid URL and wrong password in tests/test_flow.py. No real secret identified. This review does not guarantee absence of vulnerabilities.
- pip-audit reported Pillow 13.0.0 CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9). The audit listed no fixed version and the uv upgrade dry run found no newer resolution. It affects ImageMath integer operations. The application uses text PDFs, accepts no image uploads and has no identified call to those operations. Retain as an open dependency risk and recheck before release.

## Remaining gates

The founder laptop check and production security acceptance remain open. See README.md for Windows commands, SECURITY.md for advisory sources and LIMITATIONS.md for remaining scope. Recheck patched versions before production. Development verification does not imply production approval.
