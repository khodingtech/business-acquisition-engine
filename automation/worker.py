from backend.db import engine, rows, log
from intelligence.score import calculate
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.exc import OperationalError
from contextlib import asynccontextmanager


def recover():
    with engine.begin() as c:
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
        with engine.begin() as c:
            if not rows(
                c,
                "update job set state='COMPLETED',updated=unixepoch() where id=? and state='RUNNING' returning id",
                j["id"],
            ):
                return
            if j["kind"] == "Score":
                calculate(c, rows(c, "select * from business where id=?", j["bid"])[0])
            elif j["kind"] == "Reminder":
                log(c, j["bid"], "Reminder", j["note"])
            else:
                raise ValueError
    except Exception:
        with engine.begin() as c:
            c.exec_driver_sql(
                "update job set state=case when attempts>=3 then 'FAILED' else 'PENDING' end,due=unixepoch()+?,updated=unixepoch() where id=? and state='RUNNING'",
                (2 ** j["attempts"], j["id"]),
            )


@asynccontextmanager
async def lifespan(app):
    recover()
    scheduler = BackgroundScheduler()
    scheduler.add_job(tick, "interval", seconds=5, max_instances=1)
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown()
