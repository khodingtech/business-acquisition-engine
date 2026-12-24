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
        page.on("dialog", lambda dialog: dialog.accept())

        def metric(label, value):
            tile = page.locator("section").filter(
                has=page.get_by_text(label, exact=True)
            )
            expect(tile.locator("h2")).to_have_text(value)

        for label in ["Businesses", "Qualified", "Pending jobs"]:
            metric(label, "0")
        click("Theme")
        expect(page.locator("body")).to_have_class("dark")
        click("Theme")
        expect(page.locator("body")).not_to_have_class("dark")
        click("Add businesses")
        fill("Business name", "Synthetic")
        fill("Website URL", "http://127.0.0.1")
        click("Preview business")
        click("Save ready records")
        click("Synthetic")
        page.locator("select[name=stage]").select_option("Qualified")
        fill("Business contact", "Test desk")
        fill("Activity note", "Synthetic note")
        click("Save changes")
        expect(page.get_by_text("Synthetic note", exact=True)).to_be_visible()
        click("Audit website")
        expect(page.get_by_text("Check failed or URL blocked")).to_be_visible()
        fill("Service fit", "80")
        fill("Evidence or reasoning", "Test")
        click("Calculate score")
        expect(page.get_by_text("UTC · Score", exact=False).first).to_be_visible()
        fill("Total (ZAR)", "123.45")
        click("Save Proposal")
        with page.expect_download() as download:
            click("Download Proposal")
        assert download.value.path().read_bytes().startswith(b"%PDF")
        page.locator("select").nth(1).select_option("Quotation")
        fill("Total (ZAR)", "200")
        click("Save Quotation")
        with page.expect_download() as quote:
            click("Download Quotation")
        assert quote.value.path().read_bytes().startswith(b"%PDF")
        page.locator("select").nth(1).select_option("Outreach")
        click("Save Outreach")
        expect(page.get_by_text("Download Outreach", exact=False)).to_be_visible()
        page.locator("select").nth(1).select_option("Invoice")
        fill("Total (ZAR)", "99.01")
        click("Save Invoice")
        expect(page.get_by_text("Download Invoice", exact=False)).to_be_visible()
        page.locator("select").nth(2).select_option("Score")
        fill("Task note", "Cancel this task")
        page.locator('input[type="datetime-local"]').fill("2099-01-01T12:00")
        click("Schedule")
        expect(page.locator("input[name=note]").last).to_have_value("")
        fill("Task note", "Synthetic reminder")
        page.locator('input[type="datetime-local"]').fill("2020-01-01T12:00")
        click("Schedule")
        click("Automations")
        page.locator("section").filter(has_text="Cancel this task").get_by_role(
            "button", name="Cancel"
        ).click()
        expect(page.get_by_text("CANCELLED", exact=False)).to_be_visible()
        click("Overview")
        metric("Qualified", "1")
        metric("Businesses", "1")
        expect(page.get_by_role("progressbar", name="Qualified")).to_have_attribute(
            "value", "1"
        )
        click("Finance")
        click("Refresh")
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
        click("Overview")
        metric("Received", re.compile(r".*99[,.]00"))
        metric("Pending jobs", "0")
        click("Businesses")
        click("Synthetic")
        expect(page.get_by_text("Synthetic note", exact=True)).to_be_visible()
        expect(page.locator("select[name=stage]")).to_have_value("Qualified")
        expect(page.get_by_role("button", name="Download Invoice")).to_be_visible()
        click("All businesses")

        def upload(name, content):
            page.locator("input[type=file]").set_input_files(
                dict(name=name, mimeType="text/plain", buffer=content.encode())
            )

        upload("test.csv", "name\nSynthetic preview")
        expect(page.get_by_role("button", name="Save ready records")).to_be_visible()
        upload("test.csv", "bad")
        expect(page.get_by_role("status")).to_contain_text("Invalid file")
        expect(page.get_by_role("button", name="Save ready records")).to_have_count(0)
        upload("test.csv", "name,location\nSynthetic,\nOther,TestTown")
        expect(page.get_by_text("— Duplicate", exact=False)).to_be_visible()
        click("Save ready records")
        expect(page.get_by_text("— Saved", exact=False)).to_be_visible()
        import json

        upload(
            "test.json", json.dumps([{"name": f"Test record {i}"} for i in range(98)])
        )
        click("Save ready records")
        click("Next")
        click("Previous")
        fill("Name, area, industry or stage", "TestTown")
        click("Search")
        expect(page.get_by_role("button", name="Other")).to_be_visible()
        expect(page.get_by_role("button", name="Synthetic")).to_have_count(0)
        page.get_by_role("checkbox", name="Select Other").check()
        with page.expect_download() as exported:
            click("Export CSV")
        assert "TestTown" in exported.value.path().read_text(encoding="utf-8-sig")
        click("Other")
        page.get_by_text("Correct business details").click()
        fill("Correct Town", "Graskop")
        fill("Correct Source", "Synthetic second source")
        fill("Correct Website URL", "https://fixture.invalid/")
        click("Save correction")
        page.get_by_text("Sources and retention").click()
        expect(
            page.get_by_text("UTC · Synthetic second source", exact=False)
        ).to_be_visible()
        click("All businesses")
        page.get_by_text("Filter by area", exact=False).click()
        fill("Filter Province", "Mpumalanga")
        click("Search")
        expect(page.get_by_role("button", name="Other")).to_be_visible()
        click("Sign out")
        expect(page.get_by_role("button", name="Sign in")).to_be_visible()
        server.terminate()
        server.wait()
        args = server.args.copy()
        args[args.index("backend.app:app")] = "fixture_app:app"
        server = subprocess.Popen([*args, "--app-dir", "tests"])
        for _ in range(60):
            try:
                page.goto("http://127.0.0.1:" + port)
                break
            except Exception:
                time.sleep(0.2)
        fill("Password (12+ characters)", "Synthetic-only-123")
        click("Sign in")
        metric("Businesses", "100")
        click("Intelligence")
        page.get_by_text("New audit or batch", exact=True).click()
        page.get_by_role("checkbox", name=re.compile("Other.*fixture")).check()
        page.get_by_role("checkbox", name=re.compile("I have permission")).check()
        click("Queue audits")
        expect(page.get_by_text("COMPLETED · 100%", exact=True)).to_be_visible(
            timeout=35000
        )
        click("Approve recommendation")
        expect(
            page.get_by_role("button", name="Approved", exact=False).first
        ).to_be_visible()
        fill("Filter findings", "description")
        expect(
            page.get_by_text(re.compile("^#[0-9]+ · Meta description"))
        ).to_be_visible()
        for ext in ("PDF", "CSV"):
            with page.expect_download() as artifact:
                click("Download " + ext)
            assert artifact.value.path().stat().st_size > 100
        click("All audits")
        click("Lead intelligence")
        fill("Business search", "Other")
        click("Apply filters")
        with page.expect_download() as segment:
            click("Export segment CSV")
        assert "estimate_ZAR_cents" in segment.value.path().read_text("utf-8-sig")
        click("Other")
        expect(page.get_by_text("Service recommendations", exact=True)).to_be_visible()
        click("Starter")
        page.locator("summary").filter(has_text="selected ·").click()
        page.locator('input[name="selected"]').first.check()
        page.locator('input[name="once"]:visible').fill("0")
        click("Preview estimate")
        click("Save package version")
        expect(page.get_by_text(re.compile("v1 · Starter"))).to_be_visible()
        click("Catalogue")
        expect(page.get_by_text("Service catalogue · ZAR")).to_be_visible()
        click("Scoring")
        expect(page.get_by_text("Scoring rules · v1")).to_be_visible()
        click("Daily briefing")
        with page.expect_download() as brief:
            click("Export briefing CSV")
        assert "New businesses" in brief.value.path().read_text("utf-8-sig")
        click("Sales CRM")
        fill("Name, industry or location", "Other")
        click("Search opportunities")
        click("Table view")
        click("Other")
        expect(page.get_by_text("Contacts & compliance", exact=True)).to_be_visible()
        page.get_by_text("New business task", exact=True).click()
        fill("Task title", "Synthetic kickoff")
        fill("Due SAST", "2030-02-02T09:00")
        click("Create task")
        expect(
            page.locator("summary").filter(has_text="Synthetic kickoff")
        ).to_be_visible()
        click("Team")
        page.get_by_text("Create employee", exact=True).click()
        fill("Employee login", "test.staff")
        fill("Temporary password", "Synthetic-Temporary-987")
        page.locator("select[name=role]:visible").select_option("Sales")
        click("Add employee")
        expect(page.locator("summary").filter(has_text="test.staff")).to_be_visible()
        click("Analytics")
        with page.expect_download() as report:
            click("Export sales CSV")
        assert "Invoiced" in report.value.path().read_text("utf-8-sig")
        click("Document Studio")
        click("New document")
        fill("Business name", "Other")
        click("Search records")
        click("Other · #")
        page.get_by_label("Document type", exact=True).select_option("Quotation")
        click("Add line")
        fill("Item", "Fixture monthly fee")
        fill("Unit price", "125.55")
        click("Generate draft")
        expect(page.locator("article.paper").first).to_contain_text(
            "Fixture monthly fee"
        )
        click("Edit content")
        fill("Document content", "## Scope\nSynthetic scope")
        click("Save new version")
        expect(page.locator("article.paper").first).to_contain_text("Synthetic scope")
        for state in ["PENDING_APPROVAL", "APPROVED"]:
            page.get_by_text("Approval and delivery", exact=True).click()
            page.get_by_label("Action", exact=True).select_option(state)
            fill("Review comments or reference", "Synthetic decision")
            click("Record document decision")
            expect(page.locator("article.paper").first).to_contain_text(state)
        for ext in ("PDF", "HTML", "TXT"):
            with page.expect_download() as result:
                click("Export " + ext)
            assert result.value.path().stat().st_size > 100
        click("Vault")
        expect(page.get_by_text("Quotation · v2", exact=True)).to_be_visible()
        # The dashboard can render cached counts before its refresh finishes.
        with page.expect_response("**/api/breakdown") as refreshed:
            click("Overview")
        assert refreshed.value.ok
        expect(page.get_by_role("button", name="Overview")).to_be_enabled()
        metric("Businesses", "100")
        import sqlite3

        with sqlite3.connect(os.environ["KH_DB"]) as db:
            db.execute("update owner set expires=0")
        db.close()
        with page.expect_response("**/api/overview") as expired:
            click("Overview")
        assert expired.value.status == 401
        expect(page.get_by_role("button", name="Sign in")).to_be_visible()
        fill("Employee login (blank for owner)", "test.staff")
        fill("Password (12+ characters)", "Synthetic-Temporary-987")
        click("Sign in")
        fill("Current password", "Synthetic-Temporary-987")
        fill("New password (12+ characters)", "Synthetic-replacement-876")
        click("Change password")
        expect(page.get_by_role("button", name="Sign in")).to_be_visible()
        fill("Employee login (blank for owner)", "test.staff")
        fill("Password (12+ characters)", "Synthetic-replacement-876")
        click("Sign in")
        expect(page.get_by_text("Sales pipeline · 0")).to_be_visible()
        expect(page.get_by_role("button", name="Team", exact=True)).to_have_count(0)
        assert not errors, errors
        browser.close()
        print("Browser passed")
    finally:
        server.terminate()
        server.wait()
