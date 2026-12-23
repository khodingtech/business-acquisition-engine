import csv
import io
import json
import time
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Path, Response
from pydantic import BaseModel, Field

from backend.db import engine, rows
from intelligence.execution import cancel, create, event, settings
from intelligence.rules import RULES, Settings
from reports.pdf import intelligence_pdf

router = APIRouter(prefix="/intelligence")
ID = Annotated[int, Path(gt=0, lt=2**63)]
Bid = Annotated[int, Field(gt=0, lt=2**63)]


class Plan(BaseModel):
    ids: list[Bid] = Field(min_length=1, max_length=10)
    permitted: bool
    browser: bool = False
    due: datetime | None = None
    request: str = Field(min_length=8, max_length=80)


@router.post("/queue")
def queue(p: Plan):
    if not p.permitted or len(set(p.ids)) != len(p.ids):
        raise HTTPException(400, "Confirm permission for distinct businesses")
    if p.due and (p.due.tzinfo or p.due.year < 2000):
        raise HTTPException(400, "Use Johannesburg time")
    due = (
        int(p.due.replace(tzinfo=ZoneInfo("Africa/Johannesburg")).timestamp())
        if p.due
        else int(time.time())
    )
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        ids = []
        for bid in p.ids:
            b = rows(c, "select * from business where id=?", bid)
            if not b or not b[0]["url"]:
                raise HTTPException(400, "Every selected business needs a website")
            key = f"audit:{p.request}:{bid}"
            if rows(
                c,
                "select id from audit where bid=? and state in ('PENDING','RUNNING')",
                bid,
            ) or rows(c, "select id from job where request=?", key):
                raise HTTPException(409, "Duplicate audit request or active audit")
            job = c.exec_driver_sql(
                "insert into job(bid,kind,note,due,request) values(?,'Audit','Authorised website audit',?,?)",
                (bid, due, key),
            ).lastrowid
            ids.append(create(c, b[0], job, p.browser))
        return ids


@router.get("")
def dashboard(q: str = ""):
    with engine.connect() as c:
        return dict(
            businesses=rows(
                c,
                "select id,name,url from business where instr(lower(name||' '||location),lower(?)) order by name limit 100",
                q,
            ),
            audits=rows(
                c,
                "select a.id,a.bid,a.url,b.name,a.state,a.progress,a.created from audit a join business b on b.id=a.bid where instr(lower(b.name||' '||b.location),lower(?)) order by a.id desc limit 100",
                q,
            ),
            config=settings(c),
            rules={k: v[0] for k, v in RULES.items()},
        )


@router.post("/settings")
def configure(d: Settings):
    with engine.begin() as c:
        c.exec_driver_sql(
            "insert or replace into audit_config values(1,?)", (d.model_dump_json(),)
        )


def get_report(c, aid):
    found = rows(
        c,
        "select a.*,b.name from audit a join business b on b.id=a.bid where a.id=?",
        aid,
    )
    if not found:
        raise HTTPException(404, "Audit unavailable")
    a = found[0]
    for k in ("scores", "settings", "summary"):
        a[k] = json.loads(a[k])
    a["events"] = rows(
        c, "select created,message from audit_event where audit=? order by id", aid
    )
    a["findings"] = []
    for r in rows(
        c,
        "select f.id,f.data,o.id oid,o.details,o.approved from observation f left join opportunity o on o.finding=f.id where f.audit=? order by f.id",
        aid,
    ):
        f = dict(id=r["id"], **json.loads(r["data"]))
        if r["oid"]:
            f["opportunity"] = dict(
                id=r["oid"], approved=bool(r["approved"]), **json.loads(r["details"])
            )
        a["findings"].append(f)
    return a


@router.get("/audit/{aid}")
def report(aid: ID):
    with engine.connect() as c:
        a = get_report(c, aid)
        a["history"] = rows(
            c,
            "select id,state,created from audit where bid=? order by id desc",
            a["bid"],
        )
        a["peers"] = rows(
            c,
            "select b.id,b.name,(select max(id) from audit where bid=b.id and url=b.url and state in ('COMPLETED','PARTIAL','FAILED')) latest from peer p join business b on b.id=p.other where p.bid=?",
            a["bid"],
        )
        for peer in a["peers"]:
            if peer["latest"]:
                other = get_report(c, peer["latest"])
                peer.update(
                    created=other["created"],
                    url=other["url"],
                    findings=other["findings"],
                )
        return a


@router.post("/cancel/{aid}")
def stop(aid: ID):
    with engine.begin() as c:
        if not cancel(c, aid):
            raise HTTPException(409, "Already finished")


class Decision(BaseModel):
    approved: bool


@router.post("/approve/{oid}")
def approve(oid: ID, d: Decision):
    with engine.begin() as c:
        if not c.exec_driver_sql(
            "update opportunity set approved=? where id=?", (int(d.approved), oid)
        ).rowcount:
            raise HTTPException(404, "Unknown opportunity")
        aid = c.exec_driver_sql(
            "select audit from observation where id=(select finding from opportunity where id=?)",
            (oid,),
        ).scalar()
        event(
            c,
            aid,
            f"Opportunity {oid} "
            + ("approved" if d.approved else "returned to review"),
        )


class Link(BaseModel):
    other: Bid
    remove: bool = False


@router.post("/peer/{bid}")
def compare(bid: ID, d: Link):
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        if d.remove:
            c.exec_driver_sql(
                "delete from peer where bid=? and other=?", (bid, d.other)
            )
        elif (
            len(rows(c, "select id from business where id in (?,?)", bid, d.other)) != 2
            or c.exec_driver_sql(
                "select count(*) from peer where bid=?", (bid,)
            ).scalar()
            >= 4
        ):
            raise HTTPException(400, "Choose up to four distinct businesses")
        else:
            c.exec_driver_sql("insert or ignore into peer values(?,?)", (bid, d.other))


@router.get("/export/{aid}/{fmt}")
def export(aid: ID, fmt: str):
    with engine.connect() as c:
        a = get_report(c, aid)
    if not a["findings"]:
        raise HTTPException(409, "No observations available")
    headers = {
        "Content-Disposition": f"attachment; filename=audit-{aid}."
        + ("pdf" if fmt == "pdf" else "csv")
    }
    if fmt == "pdf":
        return Response(
            intelligence_pdf(a), media_type="application/pdf", headers=headers
        )
    if fmt != "csv":
        raise HTTPException(404, "Use csv or pdf")
    output = io.StringIO()
    w = csv.writer(output)
    fields = [
        "business_id",
        "audit_id",
        "id",
        "category",
        "code",
        "title",
        "description",
        "source",
        "observed",
        "value",
        "expected",
        "excerpt",
        "state",
        "confidence",
        "severity",
        "method",
        "action",
    ]
    w.writerow(fields)
    for f in a["findings"]:
        vals = ["" if f[k] is None else str(f[k]) for k in fields]
        w.writerow(
            [
                "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v
                for v in vals
            ]
        )
    return Response(
        output.getvalue().encode("utf-8-sig"), media_type="text/csv", headers=headers
    )
