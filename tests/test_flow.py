import os, tempfile, pytest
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


@pytest.fixture(autouse=True)
def reset_database():
    # Only the suite-owned temporary file may be reset.
    assert Path(engine.url.database).resolve() == Path(tmp.name).resolve() / "test.db"
    engine.dispose()
    Path(engine.url.database).unlink(missing_ok=True)
    migrate()
    client.headers.pop("Authorization", None)
    yield
    check()
    engine.dispose()


@pytest.fixture
def signed_in():
    r = client.post(
        "/session", json=dict(agency="Test", password="synthetic test only")
    )
    assert r.status_code == 200
    client.headers["Authorization"] = r.json()


@pytest.fixture
def business_record(signed_in):
    post("import", text="name,url\nSynthetic,https://example.org", save=True)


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


def test_import(signed_in):
    data = "name,location,url\nSynthetic,Cape Town,https://example.org\n SYNTHETIC ,Cape town,"
    assert post("import", text=data)[1]["result"] == "Duplicate"
    assert post("import", text=data, save=True)[0]["result"] == "Saved"
    assert post("import", text=data, save=True)[0]["result"] == "Duplicate"
    assert client.post("/api/import", json={"text": "bad"}).status_code == 400
    assert client.get("/api/business/1").json()["stage"] == "Discovered"
    check()


def test_audit(business_record, monkeypatch):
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


def test_score(
    business_record,
):
    with engine.begin() as c:
        from backend.db import log

        log(c, 1, "Website", '{"title":false,"viewport":true,"description":false}')
    result = post("score/1", fit=100, reason="test")
    assert result["score"] == 73 and result["coverage"] == 55 and result["services"]
    check()


def test_crm(
    business_record,
):
    post("crm/1", stage="Qualified", contact="", note="test")
    assert client.get("/api/overview").json()["qualified"] == 1
    check()


def test_pdf(
    business_record,
):
    n = post("document/1", kind="Proposal", amount="100.50", body="Test & <test>")
    assert client.get("/api/pdf/" + str(n)).content.startswith(b"%PDF")
    assert (
        client.post(
            "/api/document/1", json=dict(kind="Invoice", amount=10, body="test")
        ).status_code
        == 400
    )
    check()


def test_jobs(
    business_record,
):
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


def test_ledger(
    business_record,
):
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


def test_restore(business_record, tmp_path):
    from scripts.snapshot import copy
    import sqlite3

    n = post("document/1", kind="Invoice", approved=True, amount="12.00", body="test")
    post("payment/" + str(n), amount="12.00", reference="restore")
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
    from intelligence.site import fetch

    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, 0, ("93.184.216.34", 443))]
    )

    def response(self, request):
        url = request.url
        assert request.headers["host"] == "example.org"
        assert url.host == "93.184.216.34"
        assert request.extensions["sni_hostname"] == "example.org"
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            stream=httpx.ByteStream(b'<title>Test</title><img src="/x">'),
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", response)
    result = fetch("https://example.org")
    assert result["title"] and result["missing_alt"] == 1 and not result["viewport"]
    check()


def test_network_failure(business_record, monkeypatch):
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


def test_session_and_routes(signed_in):
    from fastapi.routing import APIRoute

    assert client.get("/setup").json() is False
    assert client.get("/api/breakdown").json() == []
    assert len(client.get("/api/stages").json()) == 12
    assert client.get("/api/business/999").status_code == 404
    assert client.get("/api/business/" + str(2**63)).status_code == 422
    assert client.get("/api/business?offset=-1").status_code == 422
    post("logout")
    from backend.app import api

    from backend.discovery import router

    routes = [r for r in api.routes if isinstance(r, APIRoute)] + router.routes
    assert len(routes) == 23
    for route in routes:
        if isinstance(route, APIRoute):
            path = (
                "" if route.path.startswith("/api/") else "/api"
            ) + route.path.format(number=1, id=1, bid=1)
            assert (
                client.request(next(iter(route.methods)), path, json={}).status_code
                == 401
            )
    assert client.get("/api/overview").status_code == 401
    assert (
        client.post("/session", json={"password": "wrong test password"}).status_code
        == 401
    )


def test_migrate_twice_and_filter(business_record):
    migrate()
    with engine.connect() as c:
        assert (
            c.exec_driver_sql("select version_num from alembic_version").scalar()
            == "002"
        )
        assert c.exec_driver_sql("pragma journal_mode").scalar() == "wal"
        assert c.exec_driver_sql("pragma foreign_keys").scalar() == 1
    assert client.get("/api/business?q=syn").json()[0]["name"] == "Synthetic"
    assert client.get("/api/business?q=absent").json() == []
    assert (
        post("import", text='[{"name":"!!!","location":"Town"}]')[0]["result"]
        == "Invalid"
    )
    assert client.get("/api/breakdown").json() == [{"stage": "Discovered", "total": 1}]


def test_cancel_and_conflict(business_record):
    data = dict(kind="Score", note="test", request="unique-key", due="2020-01-01T00:00")
    post("jobs/1", **data)
    assert (
        client.post("/api/jobs/1", json={**data, "note": "different"}).status_code
        == 409
    )
    post("cancel/1")
    from automation.worker import tick

    tick()
    assert client.get("/api/jobs").json()[0]["state"] == "CANCELLED"
    assert client.post("/api/cancel/1", json={}).status_code == 400


def test_payment_validation(business_record):
    n = post("document/1", kind="Invoice", body="test", approved=True, amount="10.00")
    for ref in ["  ", " A ", "A"]:
        r = client.post(f"/api/payment/{n}", json=dict(reference=ref, amount="0.01"))
        assert r.status_code == (200 if ref == " A " else 400)
    assert client.get("/api/overview").json()["received"] == 1


def test_whitespace_and_pdf_safety(business_record, monkeypatch):
    assert (
        client.post("/api/document/1", json=dict(kind="Proposal", body=" ")).status_code
        == 400
    )
    assert (
        client.post(
            "/api/jobs/1",
            json=dict(
                kind="Score", note=" ", request="empty-key", due="2026-01-01T10:00"
            ),
        ).status_code
        == 400
    )
    from PIL import Image

    monkeypatch.setattr(
        Image, "open", lambda *args, **kw: pytest.fail("Unexpected image read")
    )
    n = post("document/1", kind="Proposal", body='<img src="untrusted.tiff"/>')
    assert client.get(f"/api/pdf/{n}").content.startswith(b"%PDF")


def test_discovery_acceptance(signed_in):
    import json, csv, io

    records = [
        dict(
            name=f"Synthetic fixture {i}",
            town="Acornhoek" if i % 2 else "Hoedspruit",
            source="Synthetic test only",
            industry="Hardware stores",
        )
        for i in range(100)
    ]
    payload = json.dumps(
        records
        + [records[0], dict(name=""), dict(name="Invalid", url="file:///invalid")]
    )
    preview = post("import", text=payload)
    assert sum(x["result"] == "Ready" for x in preview) == 100
    assert client.get("/api/business").json() == []
    post("import", text=payload, save=True, origin="JSON")
    assert client.get("/api/discovery").json()["totals"] == dict(
        runs=1, saved=100, invalid=2, duplicates=1, merged=0
    )
    engine.dispose()
    migrate()
    assert client.get("/api/overview").json()["businesses"] == 100
    query = "/api/business?province=mpumalanga&town=Acornhoek&municipality=Bushbuckridge&industry=Hardware%20stores"
    matches = client.get(query).json()
    assert len(matches) == 50 and all(b["town"] == "Acornhoek" for b in matches)
    assert len(client.get("/api/business?offset=50").json()) == 50
    duplicate = json.dumps(
        [
            {
                **records[0],
                "contact": "Public desk",
                "industry": "Other",
                "source": "Test second source",
            }
        ]
    )
    assert (
        post("import", text=duplicate, merge=True, save=True)[0]["result"] == "Merged"
    )
    b = client.get("/api/business/1").json()
    assert b["contact"] == "Public desk" and b["industry"] == "Hardware stores"
    assert {s["source"] for s in b["sources"]} == {
        "Synthetic test only",
        "Test second source",
    }
    assert all(s["observed"] for s in b["sources"])
    post("correct/1", fields={"contact": "=formula", "url": "https://example.org"})
    response = client.post("/api/export", json=dict(ids=list(range(1, 101))))
    data = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert len(data) == 100 and data[0]["contact"] == "'=formula"
    assert data[0]["source"] == "Synthetic test only"
    post("bulk", ids=[1, 2], action="classify", industry="Retail stores")
    post("bulk", ids=[1, 2], action="retain", until="2020-01-01")
    assert (
        len(client.get("/api/business?expired=true&industry=Retail%20stores").json())
        == 2
    )
    post("document/2", kind="Proposal", body="protected")
    assert (
        client.post(
            "/api/bulk", json=dict(ids=[1, 2], action="erase", confirm=True)
        ).status_code
        == 409
    )
    assert client.get("/api/business/1").status_code == 200
    post("bulk", ids=[1], action="erase", confirm=True)
    assert client.get("/api/business/1").status_code == 404


def test_discovery_recovery(signed_in, monkeypatch):
    import socket, httpx
    from automation.worker import recover, tick

    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, 0, ("93.184.216.34", 443))]
    )
    calls = []

    def transport(self, request):
        calls.append(request.url)
        return httpx.Response(
            503 if len(calls) == 1 else 200,
            headers={"content-type": "text/csv"},
            stream=httpx.ByteStream(b"name,town\nSynthetic fixture,Graskop"),
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", transport)
    url = "https://example.org/permitted.csv"
    post("feeds", url=url, permission="Synthetic test only")
    for key in ["test-first", "test-retry"]:
        post("discover", feed=1, request=key, due="2020-01-01T10:00")
        if key == "test-retry":
            with engine.begin() as c:
                c.exec_driver_sql("update feed set last_fetch=null")
                c.exec_driver_sql("update job set state='RUNNING' where id=2")
            engine.dispose()
            recover()
        tick()
    tick()
    assert len(calls) == 2
    assert {j["state"] for j in client.get("/api/jobs").json()} == {
        "COMPLETED",
        "FAILED",
    }
    assert client.get("/api/overview").json()["businesses"] == 1
    assert client.get("/api/discovery").json()["history"][0]["origin"] == url
    assert client.get("/api/business/1").json()["municipality"] == "Thaba Chweu"


def test_upgrade_existing_database(tmp_path):
    import sys, subprocess, sqlite3

    path = tmp_path / "old.db"
    env = {**os.environ, "KH_DB": str(path)}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "001"], env=env, check=True
    )
    db = sqlite3.connect(path)
    db.execute(
        "insert into business(name,identity,source,created) values('Synthetic prior','syntheticprior|','Original','2026-01-01 00:00:00')"
    )
    db.commit()
    db.close()
    for _ in range(2):
        subprocess.run([sys.executable, "-m", "backend.db"], check=True, env=env)
        db = sqlite3.connect(path)
        assert db.execute(
            "select name,attribution.source,observed from business join attribution on business.id=bid"
        ).fetchall() == [("Synthetic prior", "Original", "2026-01-01 00:00:00")]
        assert not db.execute("pragma foreign_key_check").fetchall()
        db.close()


def test_same_file_merge(signed_in):
    data = "name,contact,source\nSynthetic,,A\nSynthetic,Desk,B"
    assert post("import", text=data)[1]["additions"] == {"contact": "Desk"}
    assert post("import", text=data, save=True, merge=True)[1]["result"] == "Merged"
    b = client.get("/api/business/1").json()
    assert b["contact"] == "Desk" and len(b["sources"]) == 2
    for bad in ["name,name\na,b", "name\n" + "row\n" * 501]:
        assert (
            client.post("/api/import", json=dict(text=bad, save=True)).status_code
            == 400
        )


def test_feed_guardrails(signed_in, monkeypatch):
    import socket

    monkeypatch.setattr(
        socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, 0, ("127.0.0.1", 443))]
    )
    for url in [
        "https://example.org/test",
        "http://example.org",
        "https://example.org/?token=test",
    ]:
        assert (
            client.post(
                "/api/feeds", json=dict(url=url, permission="Synthetic")
            ).status_code
            == 400
        )
