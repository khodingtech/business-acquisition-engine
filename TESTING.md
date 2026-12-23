# Verification from repository root

After scripts/install.ps1 in Windows PowerShell run the whole suite in order.

~~~powershell
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\playwright.exe install chromium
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
