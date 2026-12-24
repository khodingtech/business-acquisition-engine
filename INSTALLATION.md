# Windows 11

Use a private folder outside synced storage. Install Node.js 24 LTS with npm and Astral uv. Run PowerShell from the extracted repository root. uv downloads Python 3.12 if needed.

~~~powershell
node --version
uv --version
.\scripts\install.ps1
.\scripts\start.ps1
~~~

Open http://127.0.0.1:8000 on the same computer. Complete first setup immediately on a trusted account. Use Ctrl+C to stop. Start with the same command after reboot. Run one process only. The migration runs on every startup. If a port is occupied, stop the conflicting process before retrying. Do not expose a LAN address or use a public tunnel.

For another data file, set $env:KH_DB = 'data/restored.db' before startup. Keep using this variable in new terminals to use that file. See DATABASE.md.

## 0.5.0 upgrade

Stop the old process. Verify a backup using DATABASE.md before the first run. Existing owners leave Employee login blank. Create employees in Sales CRM → Team and require individual, private passwords. This installation is for local use only. Run the Windows verification steps in TESTING.md before operational use.

## 0.6.0 upgrade

Stop the server and verify a snapshot before running migration 006. The Document Studio needs no additional packages or online service. Check that your operating system encrypts the folder and restricts access to the database, backups and exports. See DATABASE.md for restore commands. A blank employee field signs in the existing owner. Test the editable documents only in a separate verification database.
