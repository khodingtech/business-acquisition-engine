import csv, io, json
from datetime import date, datetime
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field
from backend.db import engine, log, rows
from connectors.discovery import (
    CATEGORIES,
    PROVINCES,
    TOWNS,
    FIELDS,
    ingest,
    normalise,
    record_source,
)
from connectors.files import parse, valid_url
from intelligence.score import calculate
from intelligence.site import public_host

router = APIRouter()


class Batch(BaseModel):
    text: str
    save: bool = False
    merge: bool = False
    origin: Literal["Manual", "CSV", "JSON", "Local"] = "Local"


@router.post("/import")
def batch(b: Batch):
    with engine.begin() as c:
        if b.save:
            c.exec_driver_sql("begin immediate")
        try:
            return ingest(c, b.text, b.save, b.merge, b.origin)
        except (ValueError, TypeError, KeyError, RecursionError):
            raise HTTPException(
                400,
                "Invalid file. Use UTF-8 CSV with name header or a JSON array of objects, maximum 500 rows.",
            )


@router.get("/discovery")
def dashboard():
    with engine.connect() as c:
        return dict(
            provinces=PROVINCES,
            towns=list(TOWNS),
            categories=CATEGORIES,
            history=rows(c, "select * from discovery order by id desc limit 25"),
            feeds=rows(c, "select * from feed order by id desc"),
            totals=rows(
                c,
                "select count(*) runs,coalesce(sum(saved),0) saved,coalesce(sum(duplicates),0) duplicates,coalesce(sum(invalid),0) invalid,coalesce(sum(merged),0) merged from discovery",
            )[0],
        )


@router.get("/business")
def search(
    q: str = "",
    offset: int = Query(0, ge=0, le=2147483647),
    industry: str = "",
    town: str = "",
    province: str = "",
    municipality: str = "",
    expired: bool = False,
):
    clauses = [
        "instr(lower(name||' '||location||' '||industry||' '||stage||' '||town||' '||municipality||' '||province||' '||source),lower(?))"
    ]
    args = [q]
    for key, value in [
        ("industry", industry),
        ("town", town),
        ("province", province),
        ("municipality", municipality),
    ]:
        if value:
            clauses.append(key + "=? collate nocase")
            args.append(value.strip())
    if expired:
        clauses.append("retain_until<=date('now','+2 hours')")
    with engine.connect() as c:
        return rows(
            c,
            "select *, (select json_extract(detail,'$.score') from activity where bid=business.id and kind='Score' order by id desc limit 1) as score from business where "
            + " and ".join(clauses)
            + " order by score desc,id desc limit 50 offset ?",
            *args,
            offset,
        )


class Correction(BaseModel):
    fields: dict[str, str]


@router.post("/correct/{bid}")
def correct(bid: int, d: Correction):
    if not 0 < bid < 2**63 or not d.fields or set(d.fields) - set(FIELDS):
        raise HTTPException(400, "Invalid correction")
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        found = rows(c, "select * from business where id=?", bid)
        if not found:
            raise HTTPException(404, "Missing business")
        b = found[0]
        r = parse(json.dumps([{k: d.fields.get(k, b[k]) for k in FIELDS}]))[0]
        error = normalise(r)
        if error:
            raise HTTPException(400, error)
        changed = [k for k in FIELDS if b[k] != r[k]]
        if "name" in changed and rows(c, "select 1 from document where bid=?", bid):
            raise HTTPException(409, "Name locked to protect existing documents")
        if rows(
            c, "select id from business where identity=? and id!=?", r["identity"], bid
        ):
            raise HTTPException(409, "Duplicate name and location")
        if changed:
            c.exec_driver_sql(
                "update business set "
                + ",".join(k + "=?" for k in [*changed, "identity"])
                + " where id=?",
                (*(r[k] for k in changed), r["identity"], bid),
            )
            if "source" in changed:
                record_source(c, bid, r["source"])
            if "url" in changed:
                log(
                    c,
                    bid,
                    "Website",
                    json.dumps(
                        dict(
                            source=r["url"],
                            confidence="Unknown",
                            error="Website changed. New audit required.",
                        )
                    ),
                )
            log(c, bid, "Correction", ", ".join(changed))
            calculate(c, {**b, **r})


class Selection(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=500)


def selection(c, ids):
    if any(not 0 < i < 2**63 for i in ids):
        raise HTTPException(400, "Invalid IDs")
    data = rows(
        c,
        "select * from business where id in ("
        + ",".join("?" for _ in ids)
        + ") order by id",
        *ids,
    )
    if len(data) != len(ids):
        raise HTTPException(409, "Refresh your selection")
    return data


@router.post("/export")
def export(d: Selection):
    output = io.StringIO()
    writer = csv.writer(output)
    keys = FIELDS + ["stage", "created", "retain_until"]
    writer.writerow(keys)
    with engine.connect() as c:
        for b in selection(c, d.ids):
            writer.writerow(
                [
                    ("'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s)
                    for s in (b[k] or "" for k in keys)
                ]
            )
    return Response(
        output.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=businesses.csv"},
    )


class Bulk(Selection):
    action: Literal["classify", "retain", "erase"]
    industry: str = Field(default="", max_length=300)
    until: date | None = None
    confirm: bool = False


@router.post("/bulk")
def bulk(d: Bulk):
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        for b in selection(c, d.ids):
            bid = b["id"]
            if d.action == "erase":
                if not d.confirm or rows(
                    c,
                    "select id from document where bid=?1 union all select bid from client where bid=?1 union all select bid from offer where bid=?1 and status='Accepted' union all select id from job where bid=? and state='RUNNING'",
                    bid,
                    bid,
                ):
                    raise HTTPException(
                        409,
                        "Confirm erasure. Records with documents or running jobs are protected.",
                    )
                for table in ["job", "activity"]:
                    c.exec_driver_sql("delete from " + table + " where bid=?", (bid,))
                c.exec_driver_sql("delete from business where id=?", (bid,))
            elif d.action == "retain" and d.until:
                c.exec_driver_sql(
                    "update business set retain_until=? where id=?",
                    (d.until.isoformat(), bid),
                )
                log(c, bid, "Retention", d.until.isoformat())
            elif d.action == "classify" and d.industry.strip():
                c.exec_driver_sql(
                    "update business set industry=? where id=?",
                    (d.industry.strip(), bid),
                )
                log(c, bid, "Classification", d.industry.strip())
            else:
                raise HTTPException(400, "Choose a category or retention date")


class Feed(BaseModel):
    url: str = Field(max_length=300)
    permission: str = Field(min_length=1, max_length=300)


@router.post("/feeds")
def register(d: Feed):
    if (
        not d.permission.strip()
        or not valid_url(d.url)
        or not d.url.startswith("https://")
    ):
        raise HTTPException(400, "Provide permission and a public HTTPS URL")
    try:
        public_host(d.url)
    except (ValueError, OSError):
        raise HTTPException(400, "Cannot resolve a public IPv4 host")
    with engine.begin() as c:
        if not c.exec_driver_sql(
            "insert into feed(url,permission) values(?,?) on conflict(url) do nothing",
            (d.url, d.permission),
        ).rowcount:
            raise HTTPException(409, "Source already configured")


class Schedule(BaseModel):
    feed: int = Field(gt=0, lt=2**63)
    due: datetime
    request: str = Field(min_length=8, max_length=100)


@router.post("/discover")
def schedule(d: Schedule):
    if d.due.tzinfo or not 2000 <= d.due.year <= 2100:
        raise HTTPException(400, "Use Johannesburg local time")
    due = int(d.due.replace(tzinfo=ZoneInfo("Africa/Johannesburg")).timestamp())
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        if not rows(c, "select id from feed where id=?", d.feed):
            raise HTTPException(404, "Unknown source")
        if rows(
            c,
            "select id from job where request=? and feed_id=? and due=?",
            d.request,
            d.feed,
            due,
        ):
            return
        if rows(
            c,
            "select id from job where request=? or (feed_id=? and state in ('RUNNING','PENDING'))",
            d.request,
            d.feed,
        ):
            raise HTTPException(409, "Already scheduled")
        c.exec_driver_sql(
            "insert into job(feed_id,kind,note,due,request) values(?,'Discovery','Permitted data feed',?,?)",
            (d.feed, due, d.request),
        )
