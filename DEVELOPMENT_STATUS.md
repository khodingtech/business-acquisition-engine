# Development status · 0.6.0

## Day 6 · Commercial documents and sales communication

Development milestone. R0 budget. Deadline 1 January 2027. Tag v0.6.0 requires a successful Windows Verify run for this commit.

- Migration 006 extends existing document numbers, CRM assignments and local jobs. Document Studio includes branded drafts, versioned quotations, commercial and communication templates, review requests, local exports and the playbook. No automated delivery or new paid service.
- Linux checks passed locked dependency compatibility, production build, 82 Python tests including the prior 69, the isolated Chromium workflow and the Studio benchmark. One existing Starlette TestClient deprecation warning remains. Results and PowerShell steps are in TESTING.md.
- GitHub and PyPI still flag the Pillow advisory. Production security acceptance and founder laptop verification remain open. No live candidates were registered or contacted. Identity sources and specific permitted URLs are outstanding. See docs/REAL_VALIDATION.md, SECURITY.md and LIMITATIONS.md.

## Day 5 · Sales CRM and client management

Development only. Budget R0. Release deadline 1 January 2027. Tag v0.5.0 requires a successful Windows Verify run for the same commit.

- Added revision 005 and Sales CRM. The original workspaces remain owner-only. Employees use local role and assignment checks. One current opportunity per business supports stage changes, linked activity, consent, tasks, negotiation decisions, onboarding and client status. Payment and contract totals remain separate.
- Linux verification passed locked sync, package compatibility, production TypeScript/Vite build, all 69 pytest cases including 59 earlier tests, isolated Chromium and the 1,000-record benchmark. One Starlette TestClient deprecation warning remains. See TESTING.md for actual timings and commands.
- Founder hardware, live authorised website checks, independent security review and production acceptance remain open. The Pillow advisory is unresolved. See SECURITY.md and LIMITATIONS.md for role boundaries, legacy records, manual consent review and deferred calendar, retention and commercial features.

## Day 4 · Lead intelligence

Development milestone. R0. Deadline 1 January 2027. The v0.4.0 tag requires a successful Windows Verify run on the same commit. Check GitHub Actions for the result.

- Revision 004 extends the existing database, audit evidence, score history and local jobs. The new Lead intelligence workspace handles queue prioritisation, qualification, commercial review, service configuration, versioned package estimates, feedback, scheduled briefings and exports.
- Local checks passed on Linux with Python 3.12. Locked dependencies, production TypeScript/Vite build, 59 pytest cases including the prior 48, and a Chromium workflow covering queue filtering, exports and package creation. See TESTING.md for timing and verification commands.
- Manual contact verification and compliance review remain necessary. No external sends or live website checks. Production approval, the Pillow advisory and founder hardware measurements remain open. See SECURITY.md and LIMITATIONS.md.

## Day 3 · Business intelligence

Development milestone only. Budget R0. Deadline 1 January 2027. Windows verification of the release commit is required before tagging. Check the Verify workflow for the commit associated with the tag.

- Extended the existing profile route and job queue. Revision 003 adds attributed evidence, audit history, progress, recovery, peer associations, settings and review decisions. No backfilled or synthetic business records.
- React Intelligence supports business search, immediate and scheduled batches, settings, status, cancellation, evidence filtering, comparisons, recommendation review and PDF/CSV export. Existing lead scoring and financial documents remain separate.
- Linux production frontend build, locked dependency checks, 48 pytest cases and Chromium workflow passed. The only pytest warning concerns the Starlette TestClient httpx deprecation. Controlled HTTP fixtures and actual offline Chromium are described in TESTING.md. No live third-party website was tested.
- Pending production gates include founder laptop measurements, authorised live evidence review and the unresolved Pillow advisory. See SECURITY.md and LIMITATIONS.md before real use. Nothing is deployed or sent.


## Day 2 · Business discovery

Development only. R0 budget. Target 1 January 2027. Release tags require successful Windows verification of the associated commit. No production approval.

- Migration 002 extends the existing SQLite data. New discovery API and connector modules share validation across registration, CSV, JSON and permission-based HTTPS jobs. The React workspace includes merge review, corrections, category and geographic fields, search, selection, CSV export, history, counters and retention review.
- Local Linux checks passed. Locked sync, dependency validation, production frontend build, 23 pytest cases and the Chromium workflow passed. One Starlette TestClient deprecation warning remains. See TESTING.md for measurements.
- Isolated acceptance run saved 100 synthetic records, skipped a duplicate, rejected two invalid rows and exported all 100. It verified source history, row filtering, bulk changes, CSV formula escaping and transactional erasure. Browser verification reached 100 stored records after a second restart. A populated revision 001 database retained attribution through two upgrade runs. Mock transport verified failed feed handling, rescheduling and interrupted-job recovery. No real businesses were added and no live publisher was queried.
- Remaining scope includes founder laptop measurements, reviewing the open Pillow risk before production, and checking a real feed only with publisher permission. Exact matches, manual review, retention exclusions, feed restrictions and page sizes are documented in LIMITATIONS.md.

## Day 1 · Foundation

Tagged v0.1.1 at 6cee193 after [Windows run 51339792307](https://github.com/khodingtech/business-acquisition-engine/actions/runs/51339792307) passed installation, tests, Chromium and start.ps1. This closes the development CI gate. Founder hardware and production risk acceptance remain open.
## Historical evidence for the 0.1.0 baseline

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
