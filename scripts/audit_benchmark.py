"""Controlled HTTP transport, actual SQLite, policy, parsing and optional Chromium."""

import json
import os
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import httpx
import psutil


def benchmark(folder):
    os.environ["KH_DB"] = str(Path(folder) / "isolated.db")
    from backend.db import engine, migrate
    from intelligence.execution import create, execute

    migrate()

    def response(self, request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/sitemap.xml":
            return httpx.Response(404)
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            stream=httpx.ByteStream(
                b'<html lang="en"><title>Fixture</title><h1>Test</h1><div style="width:900px">Offline sample</div></html>'
            ),
        )

    process = psutil.Process()
    try:
        for mobile in (False, True):
            with engine.begin() as c:
                bid = c.exec_driver_sql(
                    "insert into business(name,identity,url) values('Synthetic',?,'https://example.org')",
                    (str(mobile),),
                ).lastrowid
                aid = create(c, dict(id=bid, url="https://example.org"), browser=mobile)
            peak = [0]
            stop = threading.Event()

            def watch():
                while not stop.is_set():
                    total = 0
                    for p in [process, *process.children(recursive=True)]:
                        try:
                            total += p.memory_info().rss
                        except psutil.Error:
                            continue
                    peak[0] = max(peak[0], total)
                    stop.wait(0.05)

            monitor = threading.Thread(target=watch)
            monitor.start()
            start = time.perf_counter()
            try:
                with (
                    patch(
                        "socket.getaddrinfo",
                        return_value=[(0, 0, 0, 0, ("93.184.216.34", 443))],
                    ),
                    patch.object(httpx.HTTPTransport, "handle_request", response),
                ):
                    execute(aid)
            finally:
                elapsed = time.perf_counter() - start
                stop.set()
                monitor.join()
            with engine.connect() as c:
                value = json.loads(
                    c.exec_driver_sql(
                        "select data from observation where audit=? and code='overflow'",
                        (aid,),
                    ).scalar()
                )
                if mobile and (value["state"] != "Verified" or value["value"] < 510):
                    raise RuntimeError("Offline mobile measurement failed")
            print(
                json.dumps(
                    dict(
                        mock_http=True,
                        chromium=mobile,
                        elapsed_ms=round(1000 * elapsed, 2),
                        peak_tree_rss_mib=round(peak[0] / 2**20, 2),
                        overflow=value["value"],
                    )
                )
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        benchmark(folder)
