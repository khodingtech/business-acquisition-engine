# Verification from repository root

After scripts/install.ps1 in Windows PowerShell run the whole suite in order.

~~~powershell
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\playwright.exe install chromium
.\.venv\Scripts\python.exe tests/browser.py
~~~

API tests use one disposable database, mock external web requests and test SQLite integrity. The browser test starts its own loopback server and temporary database. Tests never transmit messages or process funds. Run the browser test only after a successful production build. Windows CI is configured but has not run. The Python client emits a Starlette httpx deprecation warning.

For manual acceptance verify the backup steps in DATABASE.md on disposable data. Test a public website only after permission. Verify page evidence against the actual response. Measure resource use on the target machine and document results before release.
