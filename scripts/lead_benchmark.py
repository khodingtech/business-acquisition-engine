"""Isolated synthetic database. Run as python -m scripts.lead_benchmark."""

import json
import os
import tempfile
from pathlib import Path

import psutil

from scripts.benchmark import measure


def run(folder):
    os.environ["KH_DB"] = str(Path(folder) / "leads.db")
    from backend.db import engine, migrate
    from connectors.discovery import ingest
    from intelligence.briefing import briefing, leads

    migrate()
    with engine.begin() as c:
        data = json.dumps([dict(name=f"Synthetic test {i}") for i in range(100)])
        assert sum(x["result"] == "Saved" for x in ingest(c, data, True)) == 100

    def read(fn):
        with engine.begin() as c:
            return fn(c)

    print(
        dict(
            synthetic_leads=100,
            cold_ms=measure(lambda: read(leads), 1),
            queue_median_ms=measure(lambda: read(leads), 11),
            brief_median_ms=measure(lambda: read(briefing), 11),
            process_rss_mib=round(psutil.Process().memory_info().rss / 2**20, 2),
        )
    )
    engine.dispose()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(folder)
