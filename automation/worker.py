from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler

from backend.db import engine, log, rows
from connectors.discovery import ingest
from intelligence import execution
from intelligence.score import calculate, refresh
from intelligence.briefing import run_job
from intelligence.site import fetch


def recover():
    with engine.begin() as c:
        c.exec_driver_sql(
            "insert into audit_event(audit,message) select id,'Recovered after interruption' from audit where state='RUNNING'"
        )
        c.exec_driver_sql(
            "update audit set state='PENDING',progress=0 where state='RUNNING' and job is not null"
        )
        for a in rows(
            c, "select id,bid from audit where state='RUNNING' and job is null"
        ):
            job = c.exec_driver_sql(
                "insert into job(bid,kind,note,due,request) values(?,'Audit','Recovered manual audit',unixepoch()+30,?)",
                (a["bid"], "recover-audit:" + str(a["id"])),
            ).lastrowid
            c.exec_driver_sql(
                "update audit set job=?,state='PENDING',progress=0 where id=?",
                (job, a["id"]),
            )
        c.exec_driver_sql("update job set state='PENDING' where state='RUNNING'")


def tick():
    with engine.begin() as c:
        j = rows(
            c,
            "update job set state='RUNNING',updated=unixepoch(),attempts=attempts+1 where id=(select id from job where state='PENDING' and due<=unixepoch() order by due,id limit 1) returning *",
        )
    if not j:
        return
    j = j[0]
    try:
        if j["kind"] == "Audit":
            with engine.connect() as c:
                aid = c.exec_driver_sql(
                    "select id from audit where job=?", (j["id"],)
                ).scalar()
            execution.execute(aid)
            return
        if j["kind"] == "Discovery":
            with engine.begin() as c:
                source = rows(
                    c,
                    "update feed set last_fetch=unixepoch() where id=? and (last_fetch is null or last_fetch<=unixepoch()-60) returning url",
                    j["feed_id"],
                )
                if not source:
                    c.exec_driver_sql(
                        "update job set state='PENDING',due=unixepoch()+60,attempts=attempts-1 where id=?",
                        (j["id"],),
                    )
                    return
            url = source[0]["url"]
            text = fetch(url, feed=True)
        with engine.begin() as c:
            if not rows(
                c,
                "update job set state='COMPLETED',updated=unixepoch() where id=? and state='RUNNING' returning id",
                j["id"],
            ):
                return
            if j["kind"] in ("Prepare", "Expiry"):
                from backend.studio import run_job as studio_job

                studio_job(c, j)
            elif j["kind"] == "Task":
                from backend.sales import permitted, pause

                work = rows(c, "select * from work where id=?", j["work_id"])
                if (
                    work
                    and work[0]["kind"] == "Follow-up"
                    and not permitted(c, j["bid"])
                ):
                    pause(c, j["bid"])
                c.exec_driver_sql(
                    "update work set notified=1 where id=? and state in ('PENDING','IN_PROGRESS')",
                    (j["work_id"],),
                )
            elif j["kind"] in ("Lead refresh", "Briefing"):
                run_job(c, j)
            elif j["kind"] == "Discovery":
                records = ingest(c, text, True, False, url, j["id"])
                if all(r["result"] == "Invalid" for r in records):
                    raise ValueError
                c.exec_driver_sql(
                    "update job set note=? where id=?",
                    (f"Processed {len(records)} rows. See discovery history.", j["id"]),
                )
            elif j["kind"] == "Score":
                calculate(c, rows(c, "select * from business where id=?", j["bid"])[0])
            elif j["kind"] == "Reminder":
                log(c, j["bid"], "Reminder", j["note"])
            else:
                raise ValueError
    except Exception:
        with engine.begin() as c:
            if j["kind"] == "Audit":
                c.exec_driver_sql(
                    "update job set state='FAILED',updated=unixepoch(),note='Audit processing failed' where id=? and state='RUNNING'",
                    (j["id"],),
                )
                c.exec_driver_sql(
                    "update audit set state='FAILED',finished=current_timestamp where job=? and state='RUNNING'",
                    (j["id"],),
                )
                return
            if j["kind"] == "Discovery":
                c.exec_driver_sql(
                    "update job set state='FAILED',note='Check permission, rate limits, HTTPS, file format and source availability before rescheduling.',updated=unixepoch() where id=? and state='RUNNING'",
                    (j["id"],),
                )
                return
            c.exec_driver_sql(
                "update job set state=case when attempts>=3 then 'FAILED' else 'PENDING' end,due=unixepoch()+?,updated=unixepoch() where id=? and state='RUNNING'",
                (2 ** j["attempts"], j["id"]),
            )


def maintain_leads():
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        refresh(c)


@asynccontextmanager
async def lifespan(app):
    recover()
    scheduler = BackgroundScheduler()
    scheduler.add_job(tick, "interval", seconds=5, max_instances=1)
    scheduler.add_job(maintain_leads, "interval", seconds=60, max_instances=1)
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown()
