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
