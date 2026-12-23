import os, tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ["KH_DB"] = str(Path(tmp.name) / "test.db")
from backend.app import app, engine
from backend.db import migrate
from fastapi.testclient import TestClient

migrate()
client = TestClient(app)


def check():
    with engine.connect() as c:
        assert c.exec_driver_sql("pragma integrity_check").scalar() == "ok"
        assert not c.exec_driver_sql("pragma foreign_key_check").all()


def test_account():
    assert client.get("/api/overview").status_code == 401
    r = client.post(
        "/session", json=dict(agency="Test", password="synthetic test only")
    )
    client.headers["Authorization"] = r.json()
    assert client.get("/api/overview").json()["businesses"] == 0
    check()


def post(path, **data):
    r = client.post("/api/" + path, json=data)
    assert r.status_code == 200, r.text
    return r.json()


def test_import():
    data = "name,location,url\nSynthetic,Cape Town,https://example.org\n SYNTHETIC ,Cape town,"
    assert post("import", text=data)[1]["result"] == "Duplicate"
    assert post("import", text=data, save=True)[0]["result"] == "Saved"
    assert post("import", text=data, save=True)[0]["result"] == "Duplicate"
    assert client.post("/api/import", json={"text": "bad"}).status_code == 400
    assert client.get("/api/business/1").json()["stage"] == "Discovered"
    check()


def test_audit(monkeypatch):
    from intelligence.site import fetch
    import pytest

    for url in ["http://127.0.0.1", "http://169.254.169.254", "file:///tmp"]:
        with pytest.raises(ValueError):
            fetch(url)
    monkeypatch.setattr(
        "backend.app.fetch",
        lambda url: dict(source=url, title=False, viewport=True, description=False),
    )
    assert not post("audit/1", permitted=True)["title"]
    assert client.post("/api/audit/1", json={"permitted": False}).status_code == 400
    check()


def test_score():
    result = post("score/1", fit=100, reason="test")
    assert result["score"] == 73 and result["coverage"] == 55 and result["services"]
    check()


def test_crm():
    post("crm/1", stage="Qualified", contact="", note="test")
    assert client.get("/api/overview").json()["qualified"] == 1
    check()


def test_pdf():
    n = post("document/1", kind="Proposal", amount="100.50", body="Test & <test>")
    assert client.get("/api/pdf/" + str(n)).content.startswith(b"%PDF")
    assert (
        client.post(
            "/api/document/1", json=dict(kind="Invoice", amount=10, body="test")
        ).status_code
        == 400
    )
    check()


def test_jobs():
    from automation.worker import tick, recover

    for _ in range(2):
        post(
            "jobs/1",
            kind="Reminder",
            note="call",
            due="2020-01-01T10:00",
            request="same-key",
        )
    with engine.begin() as c:
        c.exec_driver_sql("update job set state='RUNNING'")
    recover()
    tick()
    tick()
    jobs = client.get("/api/jobs").json()
    assert len(jobs) == 1 and jobs[0]["state"] == "COMPLETED"
    check()


def test_ledger():
    n = post("document/1", kind="Invoice", approved=True, amount="12.01", body="Test")
    post("payment/" + str(n), amount="12.00", reference="A")
    assert client.get("/api/ledger").json()[0]["paid"] == 1200
    assert (
        client.post(
            "/api/payment/" + str(n), json=dict(amount=1, reference="B")
        ).status_code
        == 400
    )
    check()


def test_restore(tmp_path):
    from scripts.snapshot import copy
    import sqlite3

    copy(os.environ["KH_DB"], tmp_path / "backup")
    copy(tmp_path / "backup", tmp_path / "restored")
    db = sqlite3.connect(tmp_path / "restored")
    assert db.execute("select sum(cents) from payment").fetchone() == (1200,)
    assert db.execute("select token from owner").fetchone() == (None,)
    db.close()
    assert (
        client.post(
            "/session", headers={"Origin": "https://example.org"}, json={}
        ).status_code
        == 403
    )
    with engine.begin() as c:
        c.exec_driver_sql("update owner set expires=0")
    assert client.get("/api/jobs").status_code == 401
    check()


def test_html(monkeypatch):
    import httpx, socket
    from contextlib import contextmanager
    from intelligence.site import fetch

    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, 0, ("93.184.216.34", 443))]
    )

    @contextmanager
    def response(method, url, **kwargs):
        assert url.host == "93.184.216.34"
        assert kwargs["extensions"]["sni_hostname"] == "example.org"
        yield httpx.Response(
            200,
            headers={"content-type": "text/html"},
            stream=httpx.ByteStream(b'<title>Test</title><img src="/x">'),
        )

    monkeypatch.setattr(httpx, "stream", response)
    result = fetch("https://example.org")
    assert result["title"] and result["missing_alt"] == 1 and not result["viewport"]
    check()


def test_network_failure(monkeypatch):
    from backend.app import audit, Permission

    def fail(*args):
        raise TimeoutError

    monkeypatch.setattr("backend.app.fetch", fail)
    with engine.begin() as c:
        c.exec_driver_sql(
            "update activity set created=datetime('now','-1 minute') where kind='Website'"
        )
    assert audit(1, Permission(permitted=True))["confidence"] == "Unknown"
    check()


def test_privacy():
    from connectors.files import valid_url

    assert not valid_url("https://user:pass@example.org")
    assert not valid_url("https://example.org/?token=secret")
    assert "short" not in client.post("/session", json=dict(password="short")).text
    check()


def test_lock():
    import sqlite3

    with sqlite3.connect(os.environ["KH_DB"]) as lock:
        lock.execute("begin immediate")
        r = client.post("/session", json=dict(password="synthetic test only"))
        assert r.status_code == 503
    lock.close()
    check()
