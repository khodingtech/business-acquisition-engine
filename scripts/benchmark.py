"""Run from repository root with python -m scripts.benchmark. No operational data."""

import json, os, platform, secrets, socket, statistics, subprocess, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
import httpx, psutil


def measure(fn, count):
    samples = []
    for _ in range(count):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(samples), 3)


def run(folder):
    os.environ["KH_DB"] = str(Path(folder) / "bench.db")
    from backend.db import engine, migrate
    from automation.worker import tick
    from backend.app import audit, Permission

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    results = dict(
        os=platform.system(),
        cpu=platform.processor()
        or next(
            (
                s.split(":")[1].strip()
                for s in Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")
            ),
            "unknown",
        )
        if sys.platform == "linux"
        else platform.processor(),
        logical_cpus=psutil.cpu_count(),
        ram_gib=round(psutil.virtual_memory().total / 2**30, 2),
    )
    results["migration_ms"] = measure(migrate, 1)
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10
    ) as client:
        start = time.perf_counter()
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app:app",
                "--port",
                str(port),
                "--no-access-log",
                "--log-level",
                "error",
            ]
        )
        try:
            while time.perf_counter() - start < 30 and proc.poll() is None:
                try:
                    if client.get("/setup").raise_for_status().json() is True:
                        break
                except httpx.ConnectError:
                    time.sleep(0.025)
            else:
                raise RuntimeError("Backend unavailable")
            results["startup_ms"] = round(1000 * (time.perf_counter() - start), 2)
            client.headers["Authorization"] = (
                client.post(
                    "/session",
                    json=dict(
                        agency="Synthetic benchmark", password=secrets.token_urlsafe()
                    ),
                )
                .raise_for_status()
                .json()
            )
            data = [
                dict(name=f"Synthetic {i}", url="https://example.org")
                for i in range(100)
            ]
            client.post(
                "/api/import", json=dict(text=json.dumps(data), save=True)
            ).raise_for_status()
            process = psutil.Process(proc.pid)
            process.cpu_percent()
            results["overview_ms"] = measure(
                lambda: client.get("/api/overview").raise_for_status(), 50
            )
            results["backend_cpu_pct_one_core"] = process.cpu_percent()
            results["backend_rss_mib"] = round(process.memory_info().rss / 2**20, 2)
            with engine.connect() as c:
                results["lookup_ms"] = measure(
                    lambda: c.exec_driver_sql(
                        "select * from business where id=42"
                    ).one(),
                    100,
                )
        finally:
            proc.terminate()
            proc.wait(timeout=15)
    try:

        def response(self, req):
            if req.url.path == "/robots.txt":
                return httpx.Response(404)
            if req.url.path == "/sitemap.xml":
                return httpx.Response(404)
            return httpx.Response(
                200,
                headers={"content-type": "text/html"},
                stream=httpx.ByteStream(b"<title>Synthetic</title>"),
            )

        with (
            patch(
                "socket.getaddrinfo",
                return_value=[(0, 0, 0, 0, ("93.184.216.34", 443))],
            ),
            patch.object(httpx.HTTPTransport, "handle_request", response),
        ):

            def check():
                if not audit(1, Permission(permitted=True)).get("title"):
                    raise RuntimeError("Audit failed")

            results["mock_audit_ms"] = measure(check, 1)
        with engine.begin() as c:
            c.exec_driver_sql(
                "insert into job(bid,kind,due,request) values(1,'Score',0,'benchmark')"
            )
        results["score_job_ms"] = measure(tick, 1)
        with engine.connect() as c:
            if c.exec_driver_sql("select state from job").scalar() != "COMPLETED":
                raise RuntimeError("Job failed")
        print(json.dumps(results, indent=2))
    finally:
        engine.dispose()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(folder)
