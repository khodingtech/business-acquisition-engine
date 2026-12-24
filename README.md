# Khoding Technologies · Business Acquisition Engine

Local acquisition workspace for one agency. Development build 0.6.0. Begin with [installation](INSTALLATION.md), then [the operator guide](USER_GUIDE.md). See [verified status](DEVELOPMENT_STATUS.md), [privacy](PRIVACY.md) and [release gaps](LIMITATIONS.md) before using real records.

The React build is served by FastAPI. No SaaS subscription, browser extension, API key or hosted database is required. Initial dependency downloads need internet. Public website checks make individual outbound requests. Local records remain in data/local.db by default.

## Business discovery

Open Businesses to register records, preview UTF-8 imports and schedule permission-based discovery. Select records to export a CSV, assign categories or set review dates. See [discovery operations](USER_GUIDE.md) and [privacy boundaries](PRIVACY.md). Before upgrading an existing installation, stop the server and follow [backup instructions](DATABASE.md). Startup upgrades the database to revision 006. Use the new version in a separate folder if testing with a copy.

## Business intelligence

Open Intelligence to run or schedule permission-based audits, inspect evidence, associate comparable businesses and export reports. Review [scope and scoring](USER_GUIDE.md) before use. The optional offline layout check requires Playwright Chromium. Set up Chromium before running the full suite. No live websites are needed to run the tests.

## Lead intelligence

Use Lead intelligence to review the priority queue, inspect evidence and record eligibility decisions. Configure services and weights, preview a package and save an estimate before preparing a proposal. Daily briefing supports local scheduling, printing and CSV. This workspace uses internal decisions and actual stored records. It never sends outreach. See [the scoring and valuation guide](USER_GUIDE.md) and [benchmark instructions](TESTING.md).

## Local verification

Development milestone 0.1.1 includes a Windows startup check and an isolated benchmark. Run .\.venv\Scripts\python.exe -m scripts.benchmark after installation. See [current evidence and release gates](DEVELOPMENT_STATUS.md) before treating this as a verified Windows build.

### Windows 11 PowerShell

Use a private checkout of the repository. From the folder containing pyproject.toml, use Node 24 LTS with npm and Astral uv. Run the following commands individually and stop on any error. These tests use temporary data.

~~~powershell
node --version
uv --version
.\scripts\install.ps1
uv lock --check
uv pip check
npm.cmd --prefix frontend ls
npm.cmd --prefix frontend audit
.\.venv\Scripts\playwright.exe install chromium
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests\browser.py
~~~

For a clean startup test use a separate database. Keep this PowerShell window open.

~~~powershell
$env:KH_DB = "data\verify-$([guid]::NewGuid()).db"
.\scripts\start.ps1
~~~

In a second PowerShell window, before registration, verify that setup returns True and the page returns 200.

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/setup
(Invoke-WebRequest http://127.0.0.1:8000/ -UseBasicParsing).StatusCode
Start-Process http://127.0.0.1:8000/
~~~

Register a temporary account and enter a synthetic record. In the first window press Ctrl+C, run the following commands and sign in again. Confirm the same record appears. The database check should print 006, ok and an empty list.

~~~powershell
.\.venv\Scripts\python.exe -c "import os,sqlite3; db=sqlite3.connect(os.environ['KH_DB']); print(db.execute('select version_num from alembic_version').fetchone(), db.execute('pragma integrity_check').fetchone(), db.execute('pragma foreign_key_check').fetchall()); db.close()"
.\scripts\start.ps1
~~~

For ordinary startup stop the test server, open a fresh PowerShell window from the project root and run .\scripts\start.ps1 without the temporary KH_DB setting. Keep test and operational records separate. No paid service or API key is needed.

## Sales CRM · 0.5.0

The existing owner signs in with the employee field blank. Open Sales CRM to assign records, manage pipeline stages, record public contacts and consent, schedule internal tasks, review commercial terms and onboard clients. Team and role management are owner-only. Employees use the Sales CRM workspace with permissions checked by the backend. See [operating steps](USER_GUIDE.md), [local access boundaries](SECURITY.md) and [upgrade instructions](DATABASE.md). Keep the server on loopback.

## Document Studio · 0.6.0

Open Document Studio → Branding as the owner. Configure only verified public information. In New document select a business and format, generate a draft, edit and preview a new version, then request review. Use the Vault for version history and PDF, printable HTML or text. Only record actual authorised delivery. No email, messaging, signature or payment service is connected.

See the [operator guide](USER_GUIDE.md), [security boundaries](SECURITY.md), [document backup](DATABASE.md) and [candidate validation procedure](docs/REAL_VALIDATION.md). Use the dedicated studio for commercial versions. Earlier business-profile documents remain separate.
