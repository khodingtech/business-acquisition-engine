# Changelog

## 0.6.0 · Commercial document development milestone

- Added Document Studio, scoped business folders, editable proposals, quotations, presentation preview, agreement and scope drafts, communication templates and playbook tasks.
- Added public branding, version integrity checks, assigned review, validity tracking, archive controls and PDF, HTML and text export.
- Extended existing CRM channels, scheduler, backup coverage and isolated performance tests. Legacy outreach is internal preparation only. No new runtime dependencies.
- Migration 006 preserves previous document numbers. Live candidate validation remains blocked as recorded in docs/REAL_VALIDATION.md.

## 0.5.0 · Sales CRM development milestone

- Added local staff roles, assignment checks, employee credential management and session invalidation in backup copies.
- Added migration 005, a shared pipeline, contact review, activity history, task reminders, offer acceptance and client onboarding.
- Extended local briefings, sales reports and Chromium coverage. Added the 1,000-record benchmark and ten regression cases.
- Preserved the owner account, earlier migrations and technical opportunity records. No new dependencies.

## 0.4.0 · Lead intelligence development milestone

- Added revision 004, versioned scoring, evidence expiry, qualification decisions, consent restrictions and a prioritised queue with saved segments.
- Added a 12-category service catalogue, grouped verified recommendations, commercial decisions, versioned packages and decimal estimates. Financial receipts remain separate.
- Added proposal feedback, daily reporting, segment and briefing CSV, print view, recurring lead refresh and recoverable briefing jobs.
- Added isolated lead benchmarks, eleven backend cases and Chromium coverage. No new dependencies.

## 0.3.0 · Intelligence development milestone

- Added bounded same-host website checks, optional offline mobile measurement, attributed observations, configurable descriptive scores and reviewable service suggestions.
- Added the Intelligence workspace, historical evidence and execution logs, manually associated competitors, CSV findings and PDF reports.
- Added persistent scheduled and batch audits, cancellation, timeout retries, restart recovery, migration 003 and fixture-based verification. ReportLab retained after reviewing alternatives. Pillow advisory remains open.

## 0.2.0 · Business discovery

- Added migration 002, attributed import batches, reviewed duplicate merges, separate geography fields, public-contact corrections and searchable business filters.
- Added CSV export, bulk category and retention controls, confirmed erasure, one-time permitted public feed scheduling and recoverable discovery jobs.
- Extended isolated acceptance, migration, browser restart and permission tests. No operational business data or credentials are included.

## 0.1.1 · Day 1 development milestone

- Added isolated benchmarking and documented the unresolved Pillow advisory.

- Fixed website requests by using HTTPX Client.stream with hostname verification, pinned IPv4, disabled redirects and no environment proxy. The test now substitutes only the HTTP transport.
- Rejected invalid record identifiers, empty normalised names, blank documents, payment references and task notes. Conflicting reuse of a task key returns HTTP 409.
- Refreshed overview data on navigation, cleared stale upload previews, validated UTF-8 and returned expired sessions to sign-in.
- Isolated test databases and expanded endpoint, dashboard, import, restart and cancellation tests. Added a Windows startup smoke check to CI for the next authorised push.
- Release remains on hold pending Windows verification and advisory review.

## 0.1.0 · original development checkpoints

01 | backend, migrations, frontend | 1 pytest passed and npm build passed. Windows verification pending. Run uv run python -m pytest and npm --prefix frontend run build after setup.
02 | connectors/files.py, backend/app.py, tests | 2 passed. File preview and transactional deduplication. UI integration pending.
03 | intelligence/site.py and API | 3 passed. No redirect traversal or broken-link crawling. Live third-party checks not attempted.
04 | intelligence/score.py | 4 passed. Fixed weights with separate evidence coverage. Manual inputs require rationale.
05 | backend/app.py frontend/main.tsx | 5 passed and production build passed. Searchable pipeline list, one contact field, immutable activity history. Kanban deferred.
06 | reports/pdf.py and API | 6 passed. Saved numbered documents and PDF output. No sending.
07 | automation/worker.py and API | 7 passed. Durable score and reminder jobs, retry, cancel and restart. Single worker only.
08 | ledger API, frontend/main.tsx | 8 passed and build passed. Manual invoice approval and partial payment recording. Tax and recurring billing deferred.
09–10 | Snapshot verification, security regression suite, dashboard breakdown, evidence display, Windows scripts, documentation and browser restart coverage. Local candidate only.
