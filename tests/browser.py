import re
import tempfile, os, subprocess, sys, time, shutil, socket
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    os.environ["KH_DB"] = str(Path(temp) / "isolated.db")
    subprocess.run([sys.executable, "-m", "backend.db"], check=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = str(s.getsockname()[1])
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.app:app",
            "--port",
            port,
            "--no-access-log",
        ]
    )
    try:
        browser = pw.chromium.launch(
            executable_path=shutil.which("chromium"), args=["--disable-dev-shm-usage"]
        )
        page = browser.new_page()
        errors = []
        page.on("pageerror", errors.append)
        page.set_default_timeout(6000)
        for i in range(50):
            try:
                page.goto("http://127.0.0.1:" + port)
                break
            except Exception:
                time.sleep(0.2)

        def fill(label, value):
            page.get_by_label(label, exact=True).fill(value)

        def click(name):
            page.get_by_role("button", name=name).first.click()

        fill("Organisation", "Test")
        fill("Password (12+ characters)", "Synthetic-only-123")
        click("Create local account")
        click("Businesses")
        fill("Business name", "Synthetic")
        click("Preview business")
        click("Save ready records")
        click("Synthetic")
        fill("Evidence or reasoning", "Test")
        click("Calculate score")
        expect(page.get_by_text("UTC · Score", exact=False).first).to_be_visible()
        fill("Total (ZAR)", "123.45")
        click("Save Proposal")
        with page.expect_download() as download:
            click("Download Proposal")
        assert download.value.path().read_bytes().startswith(b"%PDF")
        page.on("dialog", lambda dialog: dialog.accept())
        page.locator("select").nth(1).select_option("Outreach")
        click("Save Outreach")
        expect(page.get_by_text("Download Outreach", exact=False)).to_be_visible()
        page.locator("select").nth(1).select_option("Invoice")
        fill("Total (ZAR)", "99.01")
        click("Save Invoice")
        expect(page.get_by_text("Download Invoice", exact=False)).to_be_visible()
        fill("Task note", "Synthetic reminder")
        page.locator('input[type="datetime-local"]').fill("2020-01-01T12:00")
        click("Schedule")
        click("Finance")
        fill("Amount (ZAR)", "99.00")
        fill("Unique reference", "test-1")
        click("Record payment")
        expect(page.get_by_text("Invoiced", exact=False)).to_contain_text(
            re.compile(r"0[,.]01")
        )
        server.terminate()
        server.wait()
        server = subprocess.Popen(server.args)
        for _ in range(60):
            try:
                page.goto("http://127.0.0.1:" + port)
                break
            except Exception:
                time.sleep(0.2)
        fill("Password (12+ characters)", "Synthetic-only-123")
        click("Sign in")
        click("Automations")
        for _ in range(12):
            if page.get_by_text("COMPLETED", exact=False).count():
                break
            time.sleep(0.6)
            click("Refresh")
        expect(page.get_by_text("COMPLETED", exact=False)).to_be_visible()
        assert not errors, errors
        browser.close()
        print("Browser passed")
    finally:
        server.terminate()
        server.wait()
