"""One worker. No database transaction remains open during an outbound read."""

import json
import threading
import time

from backend.db import engine, log, rows
from intelligence.inspect_site import inspect
from intelligence.policy import Cancelled
from intelligence.rules import Settings, offer, scores
from intelligence.score import calculate

worker = threading.Lock()


def settings(c):
    row = c.exec_driver_sql("select settings from audit_config").scalar()
    return Settings.model_validate_json(row) if row else Settings()


def event(c, aid, message):
    c.exec_driver_sql(
        "insert into audit_event(audit,message) values(?,?)", (aid, message)
    )


def create(c, b, job=None, browser=False):
    cfg = settings(c).model_dump()
    cfg["browser"] = browser
    aid = c.exec_driver_sql(
        "insert into audit(bid,url,job,state,settings) values(?,?,?,?,?)",
        (b["id"], b["url"], job, "PENDING" if job else "RUNNING", json.dumps(cfg)),
    ).lastrowid
    event(
        c,
        aid,
        "Permission confirmed. Queued" if job else "Permission confirmed. Manual run",
    )
    return aid


def cancel(c, aid):
    row = rows(
        c,
        "update audit set state='CANCELLED',finished=current_timestamp where id=? and state in ('PENDING','RUNNING') returning job",
        aid,
    )
    if not row:
        return False
    if row[0]["job"]:
        c.exec_driver_sql(
            "update job set state='CANCELLED',updated=unixepoch() where id=?",
            (row[0]["job"],),
        )
    event(c, aid, "Cancelled. Any in-flight response is discarded.")
    return True


def execute(aid, fetch=inspect):
    with worker:
        with engine.begin() as c:
            match = rows(
                c,
                "update audit set state='RUNNING',progress=1 where id=? and state in ('PENDING','RUNNING') returning *",
                aid,
            )
            if not match:
                return {"cancelled": True}
            a = match[0]
            config = json.loads(a["settings"])
            cfg = Settings.model_validate(config)
            event(c, aid, "Checking permissions and public address")
            current = c.exec_driver_sql(
                "select url from business where id=?", (a["bid"],)
            ).scalar()
            if current != a["url"]:
                cancel(c, aid)
                return {"cancelled": True}
        last = -1

        def progress(n):
            nonlocal last
            with engine.begin() as c:
                if n != last:
                    if not c.exec_driver_sql(
                        "update audit set progress=? where id=? and state='RUNNING'",
                        (min(95, 5 + n * 7), aid),
                    ).rowcount:
                        raise Cancelled
                    event(
                        c,
                        aid,
                        "Static checks complete"
                        if n == 13
                        else f"Request {n + 1} of at most 12",
                    )
                    last = n
                elif (
                    c.exec_driver_sql(
                        "select state from audit where id=?", (aid,)
                    ).scalar()
                    != "RUNNING"
                ):
                    raise Cancelled

        try:
            result = fetch(
                a["url"], config=cfg, browser=config["browser"], progress=progress
            )
        except Cancelled:
            return {"cancelled": True}
        except Exception:
            result = dict(
                source=a["url"],
                confidence="Unknown",
                error="Check failed or URL blocked",
            )
        findings = result.pop("findings", [])
        if not findings and "error" in result:
            findings = [
                dict(
                    code="available",
                    title="Page check failed",
                    source=a["url"],
                    category="Website",
                    method="HTTP",
                    state="Check failed",
                    value=None,
                    passed=None,
                    expected=None,
                    description="Request or parsing failed",
                    excerpt="No confirmed result",
                    confidence=0,
                    severity="Information",
                    action="Review manually",
                    observed=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                )
            ]
        state = (
            "FAILED"
            if "error" in result
            else "PARTIAL"
            if any(f["state"] == "Check failed" for f in findings)
            else "COMPLETED"
        )
        with engine.begin() as c:
            c.exec_driver_sql("begin immediate")
            if (
                c.exec_driver_sql("select state from audit where id=?", (aid,)).scalar()
                != "RUNNING"
            ):
                return {"cancelled": True}
            b = rows(c, "select * from business where id=?", a["bid"])[0]
            if b["url"] != a["url"]:
                cancel(c, aid)
                return {"cancelled": True}
            if a["job"]:
                attempts = c.exec_driver_sql(
                    "select attempts from job where id=?", (a["job"],)
                ).scalar()
                if result.get("retryable") and attempts <= cfg.retries:
                    c.exec_driver_sql(
                        "update job set state='PENDING',due=unixepoch()+?,updated=unixepoch() where id=?",
                        (30 * 2 ** (attempts - 1), a["job"]),
                    )
                    c.exec_driver_sql(
                        "update audit set state='PENDING',progress=0 where id=?", (aid,)
                    )
                    event(c, aid, "Timeout. Bounded retry scheduled")
                    return result
                c.exec_driver_sql(
                    "update job set state=?,updated=unixepoch(),note=? where id=?",
                    (
                        "FAILED" if state == "FAILED" else "COMPLETED",
                        f"Audit #{aid} · {state}",
                        a["job"],
                    ),
                )
            result["audit_id"] = aid
            for f in findings:
                f.update(business_id=b["id"], audit_id=aid)
                fid = c.exec_driver_sql(
                    "insert into observation(audit,code,data) values(?,?,?)",
                    (aid, f["code"], json.dumps(f)),
                ).lastrowid
                proposal = offer(f, cfg)
                if proposal:
                    c.exec_driver_sql(
                        "insert into opportunity(finding,details) values(?,?)",
                        (fid, json.dumps(proposal)),
                    )
            c.exec_driver_sql(
                "update audit set state=?,progress=100,finished=current_timestamp,scores=?,summary=? where id=?",
                (state, json.dumps(scores(findings, cfg)), json.dumps(result), aid),
            )
            event(c, aid, state)
            log(c, b["id"], "Website", json.dumps(result))
            calculate(c, b)
            return result
