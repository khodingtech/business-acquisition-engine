# Development status · 0.1.0 · local candidate

The remote returned no refs. Work is local only. These checkpoints record incremental slices, not accepted calendar days. Use TESTING.md for Windows commands at every checkpoint. See LIMITATIONS.md for unresolved scope.

- 01 | backend, migrations, frontend | 1 pytest passed and npm build passed. Windows verification pending. Run uv run python -m pytest and npm --prefix frontend run build after setup.
- 02 | connectors/files.py, backend/app.py, tests | 2 passed. File preview and transactional deduplication. UI integration pending.
- 03 | intelligence/site.py and API | 3 passed. No redirect traversal or broken-link crawling. Live third-party checks not attempted.
- 04 | intelligence/score.py | 4 passed. Fixed weights with separate evidence coverage. Manual inputs require rationale.
- 05 | backend/app.py frontend/main.tsx | 5 passed and production build passed. Searchable pipeline list, one contact field, immutable activity history. Kanban deferred.
- 06 | reports/pdf.py and API | 6 passed. Saved numbered documents and PDF output. No sending.
- 07 | automation/worker.py and API | 7 passed. Durable score and reminder jobs, retry, cancel and restart. Single worker only.
- 08 | ledger API, frontend/main.tsx | 8 passed and build passed. Manual invoice approval and partial payment recording. Tax and recurring billing deferred.
- 09 | scripts/snapshot.py, tests, backend, frontend | 13 tests passed in 7.82 s on Linux, including migration, backup and restore, mock site evidence, network failure, expired access, lock handling and job recovery. Fixed a React navigation crash found during browser testing.
- 10 | scripts, CI, docs and tests/browser.py | TypeScript and Vite passed. Chromium passed account creation, business entry, scoring, PDF download, outreach draft, invoice, partial payment, restart and scheduled reminder completion. Final JavaScript bundle 240.92 KB (76.44 KB gzip). One test client deprecation warning.

## Release decision

Hold v1.0. Next verify the Windows clean install and target hardware, review privacy controls, run a permitted live audit and complete the missing acceptance coverage. API tests were run incrementally. Browser integration verification was consolidated after the UI was connected. No CI result, live outbound audit or Windows result is claimed.
