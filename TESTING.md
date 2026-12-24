# Verification from repository root

After scripts/install.ps1 in Windows PowerShell run the whole suite in order.

~~~powershell
npm.cmd --prefix frontend run build
.\.venv\Scripts\playwright.exe install chromium
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests/browser.py
~~~

API tests use a fresh disposable database per case, mock external web requests and test SQLite integrity. The browser test starts its own loopback server and temporary database. Tests never transmit messages or process funds. Run the browser test only after a successful production build. Windows CI passed for f5f31d0. The revised startup workflow also passed at b257571. The Python client emits a Starlette httpx deprecation warning.

For manual acceptance verify the backup steps in DATABASE.md on disposable data. Test a public website only after permission. Verify page evidence against the actual response. Measure resource use on the target machine and document results before release.

## Local benchmark

After installation run from the repository root in PowerShell.

~~~powershell
.\.venv\Scripts\python.exe -m scripts.benchmark
~~~

Uses a separate temporary SQLite file with 100 synthetic rows. Startup measures process launch to /setup after a separate migration. Overview is median latency across 50 sequential authenticated requests. CPU is backend CPU relative to one core during those requests. RSS is a snapshot afterward. Lookup is the median of 100 warm primary-key reads. One audit uses a mocked HTTP transport and real HTML processing, scoring and persistence. One score job includes claim and commit without scheduler wait. Repeat on the founder laptop with normal workloads closed.

Linux reference run on an AMD EPYC 9V74 virtual environment, two CPU-equivalents and 8 GiB cgroup limit. Migration 36.493 ms, startup 1548.13 ms, overview 3.958 ms, CPU 70.3%, RSS 77.33 MiB, lookup 0.017 ms, mocked audit 76.963 ms and job 5.195 ms. These are observations on the development host only.

## Day 2 verification

The 0.2.0 Linux run passed 23 pytest cases and the Chromium test, with mock transport for website and feed access. The same host measured startup 934.32 ms, migration 13.888 ms, backend RSS 77.83 MiB, CPU 77.3% of one core under continuous requests, median overview 2.213 ms, lookup 0.021 ms, mocked audit 74.977 ms and score job 3.511 ms. These are individual runs, not a performance comparison. CI results are attached to the commit under GitHub Actions → Verify.

## Day 3 verification

Run the installation and Chromium commands above, then from the repository root in Windows PowerShell run both measurements.

~~~powershell
.\.venv\Scripts\python.exe -m scripts.benchmark
.\.venv\Scripts\python.exe -m scripts.audit_benchmark
~~~

Both scripts use disposable databases. The second samples summed RSS of the Python process and its descendants every 50 ms. Summed RSS may count shared pages more than once and miss brief peaks. The timed section includes policy delays, request construction, parsing, optional offline Chromium and persistence. DNS and HTTP responses are mocked. The fixture declares a 900 px wide box on a 390 px viewport. No live network speed or user-site accessibility is measured.

Linux reference, AMD EPYC 9V74 virtual host, two CPU-equivalents and 8 GiB cgroup limit, 0.3.0. Static audit 2080.73 ms and 68.05 MiB peak tree RSS. Offline Chromium audit 6359.18 ms and 715.46 MiB peak tree RSS. Observed overflow 518 px including browser margins. Separate backend benchmark measured startup 1857.54 ms, migration 19.61 ms, 84.78 MiB RSS, 67.4% of one CPU during requests, median overview 2.84 ms, lookup 0.02 ms and score job 15.106 ms. These are single-run measurements. No founder laptop results are implied.

The suite exercises pinning, robots, re-resolution, redirect rejection, limits, HTTP and browser failures, idempotency, cancellation, interrupted jobs, scores, recommendations, approvals, comparisons and exports. The final browser restart uses tests/fixture_app.py with a transport restricted to fixture.invalid and no remote access. The production launcher uses backend.app exclusively.

## Day 4

Run the installation and verification commands above, then run the lead benchmark in a fresh process.

~~~powershell
.\.venv\Scripts\python.exe -m scripts.lead_benchmark
~~~

The benchmark creates a temporary, isolated database and loads 100 synthetic businesses without audits. On the Linux AMD EPYC 9V74 virtual host with two CPU-equivalents and an 8 GiB limit, initial scoring and queue retrieval took 51.438 ms. Eleven warm samples per operation gave medians of 3.577 ms for queue retrieval and 6.714 ms for briefing generation. Benchmark process RSS was 56.76 MiB. These are in-process database and rule measurements excluding HTTP, browser rendering and website traffic. Repeat on the founder's machine.

Added isolated API and database checks for unknown and stale evidence, low coverage, boundaries, weight versions, reviewed restrictions, duplicate detection, service conflicts, dependencies, package costs and discounts, segment exports, proposal outcomes, briefing counts and restarted jobs. Chromium also verifies lead search, segment download, package preview and persistence, scoring and catalogue navigation and briefing export. The populated migration test exercises 002 through 003 to 004.

The separate Day 4 application benchmark on this host measured 31.595 ms migration, 1753.77 ms startup, 5.427 ms median overview, 67.6% of one core during the request loop, 85.77 MiB backend RSS, 0.021 ms median lookup, 2065.331 ms mocked audit and 7.669 ms score job.

## Day 5 · Sales verification

After installing and running the suite above, benchmark the CRM from the repository root.

~~~powershell
.\.venv\Scripts\python.exe -m scripts.benchmark --sales
~~~

The isolated run uses 1,000 synthetic businesses and 1,000 synthetic tasks. Credentials are ephemeral. Eleven sequential requests per CRM endpoint give median latency. Timeline timing is a separate direct SQL read. An employee signs in, replaces a temporary password and requests the current permission set. No live website is needed. The local benchmark ran on Linux, AMD EPYC 9V74, two CPU-equivalents and an 8 GiB cgroup limit. It can vary with concurrent test workloads.

| Measurement | Development host |
|---|---:|
| Startup after migration | 2482.42 ms |
| Backend RSS | 90.62 MiB |
| Pipeline page | 30.837 ms |
| Profile | 10.655 ms |
| Tasks page | 19.805 ms |
| Timeline SQL | 0.016 ms |
| Sales analytics | 31.699 ms |
| Employee permission API | 6.182 ms |

Additional regressions exercise endpoint authentication, grant changes and revocation, employee record scope, password replacement, snapshot restoration, 004 upgrades, historical data integrity, closure and reopening, suppression, dependencies, interrupted tasks, recurrence, activities, offer approval, onboarding replay, renewal and receipt separation. Browser coverage adds CRM filtering, task entry, creating an employee, report download, expired owner authentication, password change and the employee's scoped board.

## Day 6 · Document Studio

Run the standard installation, Chromium setup, pytest and browser commands above. Then run the following in PowerShell.

~~~powershell
.\.venv\Scripts\python.exe -m scripts.benchmark --studio
~~~

This exercise uses a temporary server, disposable database, synthetic businesses and a mocked website transport. Eleven sequential samples per operation yield median elapsed milliseconds over localhost. Approval timing includes creating a draft, requesting review and recording internal approval. The batch measures one sequential set of twenty drafts. This does not simulate sending, signing or receiving payments.

Thirteen added tests exercise authentication, reassignment, verified findings and package data, incomplete evidence, tax and discount arithmetic, historical versions, channel restrictions, upload and template safety, document expiry, interrupted work, backup and restoration, populated 005 migration, format coverage, archive and stale reminder cancellation. The tampering test disables the immutable-edition trigger in its own disposable database only to verify independent checksum detection. Chromium covers quotation composition, editing, approving, downloading three formats and vault retrieval.

Linux development run on AMD EPYC 9V74 with two CPU-equivalents and an 8 GiB cgroup limit. Startup after migration took 2391.14 ms. Backend RSS was 90.34 MiB. Median proposal creation was 13.090 ms, quotation creation 11.355 ms, PDF 18.205 ms, preview 4.776 ms, search 14.628 ms and creation through approval 36.465 ms. Twenty sequential drafts took 315.284 ms. Repeat on the founder's Windows computer before hardware acceptance.
