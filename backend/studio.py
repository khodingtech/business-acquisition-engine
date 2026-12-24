"""Scoped commercial documents, immutable editions and review transitions."""

import hashlib
import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from threading import BoundedSemaphore
from typing import Literal

from fastapi import APIRouter, Query, Response
from pydantic import Field

from backend.db import log, rows
from backend.sales import blocked, business, epoch, scope, task, zone
from backend.team import Session, access, audit, check, rights
from intelligence.commercial import ID, Input, Reason, catalogue, last, record
from intelligence.qualification import recommendations
from intelligence.score import calculate
from reports.studio import (
    Brand,
    Line,
    compose,
    export,
    guide,
    logo,
    messages,
    purposes,
    sections,
    tones,
    totals,
)

router = APIRouter(prefix="/studio")
formats = list(sections) + messages
worker = BoundedSemaphore(1)


def today():
    return datetime.now(zone).date()


def encode(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)


def checksum(data):
    return hashlib.sha256(data.encode()).hexdigest()


def setting(c, name, default):
    r = c.exec_driver_sql(
        "select data from studio_setting where name=?", (name,)
    ).scalar()
    return json.loads(r) if r else default


def brand(c):
    return Brand.model_validate(
        setting(
            c, "brand", {"name": c.exec_driver_sql("select agency from owner").scalar()}
        )
    )


def put(c, u, key, data):
    c.exec_driver_sql(
        "insert or replace into studio_setting values(?,?)", (key, encode(data))
    )
    audit(c, u, "Updated " + key)


def permission(c, eid):
    row = rows(
        c, "select id,role,reset from employee where id=? and status='Active'", eid
    )
    check(row and not row[0]["reset"], "Active employee required", 403)
    u = row[0]
    u["rights"] = (
        rights
        if eid == 1
        else [
            x["permission"]
            for x in rows(
                c, "select permission from grant_role where role=?", u["role"]
            )
        ]
    )
    return u


def authorised(u, edit=False):
    check(
        "prices" in u["rights"]
        and ("sell" in u["rights"] or (not edit and "approve" in u["rights"]))
    )


@router.post("/brand")
def branding(d: Brand, session: Session):
    c, u = access(session, owner=True)
    check(
        len(d.model_dump_json(exclude={"logo"})) < 4000
        and d.vat <= 100
        and (not d.vat or d.tax_reference),
        "Limit branding to 4,000 characters and document verified VAT status",
        400,
    )
    logo(d.logo)
    put(c, u, "brand", d.model_dump(mode="json"))


class Playbook(Input):
    entries: dict[str, Reason]


@router.post("/guide")
def playbook(d: Playbook, session: Session):
    c, u = access(session, owner=True)
    check(d.entries.keys() == guide.keys(), "Retain all checklists", 400)
    put(c, u, "guide", d.entries)


@router.get("/config")
def config(session: Session):
    c, u = access(session)
    return dict(
        kinds=formats,
        channels=messages,
        tones=tones,
        purposes=purposes,
        guide=setting(c, "guide", guide),
        brand=brand(c) if u["id"] == 1 else None,
    )


@router.get("/context")
def context(bid: int, session: Session):
    c, u = access(session)
    authorised(u)
    check(0 < bid < 2**63, "Invalid ID", 400)
    b = business(c, u, bid)
    reviewers = rows(
        c,
        """select e.id,e.login from employee e where status='Active' and reset=0 and (id=1 or ((select count(*) from grant_role where role=e.role and permission in ('approve','prices'))=2 and (e.id=? or exists(select 1 from grant_role where role=e.role and permission='all'))))""",
        b["rep"],
    )
    return dict(
        name=b["name"],
        reviewers=[
            dict(**x, communications="sell" in permission(c, x["id"])["rights"])
            for x in reviewers
        ],
        contacts=rows(
            c,
            "select id,label,preference,permission from channel where bid=? and archived=0",
            bid,
        )
        if "sell" in u["rights"]
        else [],
        packages=[
            dict(version=r["version"], name=json.loads(r["data"])["input"]["name"])
            for r in rows(
                c,
                "select version,data from package_version where bid=? order by version desc",
                bid,
            )
        ],
    )


class Content(Input):
    body: str = Field(default="", max_length=16000)
    expiry: date | None = None
    months: int = Field(default=1, ge=1, le=120)
    items: list[Line] = Field(default_factory=list, max_length=40)
    package: ID | None = None
    contact: ID | None = None
    purpose: str = Field(default="Introduction", max_length=60)
    tone: str = Field(default="Professional", max_length=24)
    basis: str = Field(default="", max_length=300)
    reviewed: bool = False


class Create(Content):
    bid: ID
    kind: str = Field(max_length=50)
    key: str = Field(pattern="^[a-zA-Z0-9_-]{8,90}$")
    due: datetime | None = None


class Edit(Content):
    doc: ID
    version: ID


def contact_gate(c, b, kind, d):
    if kind not in messages:
        return None
    r = last(c, "lead_review", b["id"])
    check(
        not (
            blocked(c, b["id"])
            or b["paused"]
            or b["archived"]
            or r.get("suppressed")
            or r.get("permission") == "Denied"
            or r.get("preference") == "None"
            or b["stage"] in ("Dormant", "Closed lost", "Disqualified")
        ),
        "Communication restricted",
        403,
    )
    check(
        d.reviewed and d.basis and d.purpose in purposes and d.tone in tones,
        "Review lawful purpose and document consent",
        403,
    )
    pref = "Phone" if kind == "Telephone" else kind
    check(
        r.get("preference", "Unknown") in ("Unknown", pref),
        "Lead channel restriction",
        403,
    )
    channel = rows(
        c,
        """select * from channel where id=? and bid=? and preference=? and archived=0 and source!='' and permission='Consent' and proof!='' and verified between date('now','+2 hours','-'||(select days from scoring_rule order by version desc limit 1)||' days') and date('now','+2 hours')""",
        d.contact,
        b["id"],
        pref,
    )
    check(
        channel,
        "A current verified contact and consent for this channel are required",
        403,
    )
    if d.purpose in ("Onboarding message", "Renewal reminder", "Retention"):
        check(
            rows(
                c,
                "select bid from client where bid=? and status not in ('CANCELLED','COMPLETED')",
                b["id"],
            ),
            "Confirm an existing customer relationship",
            403,
        )
    return checksum(encode(channel[0]))


def snapshot(c, u, b, kind, d):
    check(
        kind in formats and not b["archived"],
        "Select an active opportunity and format",
        400,
    )
    if kind in ("Proposal", "Quotation") and not d.expiry:
        d.expiry = today() + timedelta(days=30)
    check(
        not d.expiry or today() <= d.expiry < date(2100, 12, 31),
        "Validity date has passed",
        400,
    )
    check(not d.items or kind == "Quotation", "Line items belong to quotations", 400)
    gate = contact_gate(c, b, kind, d)
    company = brand(c)
    calculate(c, b)
    matched = recommendations(c, b["id"], catalogue(c))
    package = None
    warnings = []
    if d.package:
        check(
            kind not in messages, "Choose a package for commercial documents only", 400
        )
        rec = rows(
            c,
            "select data from package_version where bid=? and version=?",
            b["id"],
            d.package,
        )
        check(rec, "Unknown package", 400)
        package = json.loads(rec[0]["data"])
        hours = package["estimate"]["hours"]
        if hours is None or company.capacity is None:
            warnings.append("Check available team hours and dependencies")
        elif Decimal(hours) > company.capacity:
            warnings.append("Estimated workload exceeds recorded available hours")
        if kind == "Quotation" and not d.items:
            e = package["estimate"]
            d.months = package["input"]["months"]
            for k, n in [
                ("Setup", "once"),
                ("Monthly", "monthly"),
                ("Advertising", "advertising"),
                ("Third party", "third_party"),
            ]:
                if e[n]:
                    d.items.append(
                        Line(
                            label=package["input"]["name"] + " · " + k,
                            kind=k,
                            unit=zar_decimal(e[n]),
                        )
                    )
    if not d.body:
        d.body = compose(d, b, company, matched, package, kind)
    check(
        len(d.body) <= 16000
        and len(d.body.splitlines()) <= 400
        and not any(ord(ch) < 32 and ch not in "\r\n\t" for ch in d.body),
        "Shorten document or remove control characters",
        400,
    )
    if kind == "Scope of work" and not package:
        warnings.append("No package workload supplied")
    display = company.model_dump(mode="json")
    display.pop("capacity")
    display.pop("tax_reference")
    if kind != "Quotation":
        display.pop("vat")
    if kind not in ("Quotation", "Draft agreement"):
        display.pop("payment")
    return dict(
        brand=display,
        customer=b["name"],
        content=d.model_dump(mode="json"),
        gate=gate,
        warnings=warnings,
        totals=totals(d.items, d.months, company.vat) if kind == "Quotation" else None,
    )


def zar_decimal(n):
    return f"{n // 100}.{n % 100:02}"


def action(c, u, doc, version, state, note=""):
    c.exec_driver_sql(
        "insert into doc_action(doc,version,actor,state,comment) values(?,?,?,?,?)",
        (doc, version, u["id"], state, note),
    )


def close_reminder(c, doc, v, completed=False):
    origin = f"review:KH-{doc:06}-v{v}"
    c.exec_driver_sql(
        "update job set state='CANCELLED' where work_id in (select id from work where origin=?) and state in ('PENDING','RUNNING')",
        (origin,),
    )
    c.exec_driver_sql(
        "update work set state=?,notified=0 where origin=? and state not in ('COMPLETED','CANCELLED')",
        ("COMPLETED" if completed else "CANCELLED", origin),
    )


def save(c, u, doc, v, s):
    if v > 1:
        close_reminder(c, doc, v - 1)
    raw = encode(s)
    expiry = s["content"]["expiry"]
    c.exec_driver_sql(
        "insert into edition(doc,version,author,data,checksum) values(?,?,?,?,?)",
        (doc, v, u["id"], raw, checksum(raw)),
    )
    c.exec_driver_sql(
        "update studio set version=?,state='DRAFT',reviewer=null,expiry=? where doc=?",
        (v, expiry, doc),
    )
    c.exec_driver_sql(
        "update document set cents=? where id=?",
        ((s["totals"] or {}).get("total", 0), doc),
    )
    action(c, u, doc, v, "DRAFT")
    if expiry:
        due = epoch(
            datetime.combine(
                date.fromisoformat(expiry) + timedelta(days=1), datetime.min.time()
            )
        )
        c.exec_driver_sql(
            "insert into job(kind,note,request,due) values('Expiry',?,?,?)",
            (str(doc), f"expire:{doc}:{v}", due),
        )


def prepare(c, u, d):
    authorised(u, True)
    b = business(c, u, d.bid)
    key = f"studio:{u['id']}:{d.key}"
    existing = rows(
        c,
        "select s.doc,d.bid,d.kind from studio s join document d on d.id=s.doc where s.request=?",
        key,
    )
    if existing:
        check(
            existing[0]["bid"] == d.bid and existing[0]["kind"] == d.kind,
            "Request key conflict",
            409,
        )
        return existing[0]["doc"]
    content = Content.model_validate(d.model_dump(include=set(Content.model_fields)))
    snap = snapshot(c, u, b, d.kind, content)
    doc = c.exec_driver_sql(
        "insert into document(bid,kind,body,cents) values(?,?,'',0)", (d.bid, d.kind)
    ).lastrowid
    c.exec_driver_sql(
        "insert into studio(doc,author,version,state,request) values(?,?,1,'DRAFT',?)",
        (doc, u["id"], key),
    )
    save(c, u, doc, 1, snap)
    log(c, d.bid, d.kind, "#" + str(doc))
    audit(c, u, "Document created", d.bid, document=doc)
    if d.kind == "Proposal":
        record(c, "Prepared", dict(proposal=doc), d.bid)
        calculate(c, b)
    return doc


@router.post("/create")
def create(d: Create, session: Session):
    c, u = access(session)
    authorised(u, True)
    business(c, u, d.bid)
    if d.due:
        check(
            d.kind in ("Proposal", "Quotation", "Onboarding") and not d.body,
            "Schedule only automatic commercial drafts",
            400,
        )
        key = f"prepare:{u['id']}:{d.key}"
        old = rows(
            c,
            "select job,data from preparation join job on job.id=preparation.job where request=?",
            key,
        )
        if old:
            check(old[0]["data"] == d.model_dump_json(), "Request conflict", 409)
            return dict(job=old[0]["job"])
        job = c.exec_driver_sql(
            "insert into job(bid,kind,note,request,due) values(?,'Prepare','Studio draft',?,?)",
            (d.bid, key, epoch(d.due)),
        ).lastrowid
        c.exec_driver_sql(
            "insert into preparation(job,author,data) values(?,?,?)",
            (job, u["id"], d.model_dump_json()),
        )
        return dict(job=job)
    return dict(doc=prepare(c, u, d))


def expire(c):
    for r in rows(
        c,
        "select doc,version from studio where expiry<date('now','+2 hours') and state in ('DRAFT','PENDING_APPROVAL','APPROVED','ISSUED')",
    ):
        close_reminder(c, r["doc"], r["version"])
        c.exec_driver_sql("update studio set state='EXPIRED' where doc=?", (r["doc"],))
        c.exec_driver_sql(
            "insert into doc_action(doc,version,state,comment) values(?,?,'EXPIRED','Validity elapsed')",
            (r["doc"], r["version"]),
        )


def run_job(c, j):
    if j["kind"] == "Expiry":
        expire(c)
        return
    r = rows(c, "select * from preparation where job=?", j["id"])[0]
    if not r["result"]:
        doc = prepare(
            c, permission(c, r["author"]), Create.model_validate_json(r["data"])
        )
        c.exec_driver_sql("update preparation set result=? where job=?", (doc, j["id"]))


def get(c, u, doc, v=None, strict=True):
    authorised(u)
    check(0 < doc < 2**63 and (v is None or 0 < v < 2**63), "Invalid number", 400)
    expire(c)
    result = rows(
        c,
        """select s.*,d.bid,d.kind,e.created,e.author writer,e.data,e.checksum,e.version edition from studio s join document d on d.id=s.doc join edition e on e.doc=s.doc and e.version=coalesce(?,s.version) where s.doc=?""",
        v,
        doc,
    )
    check(result, "Unknown document", 404)
    r = result[0]
    b = business(c, u, r["bid"])
    raw = r.pop("data")
    check(checksum(raw) == r["checksum"], "Integrity check failed", 409)
    r.update(json.loads(raw))
    r["number"] = f"KH-{doc:06}-v{r['edition']}"
    if r["edition"] != r["version"]:
        r["state"] = "SUPERSEDED"
    if strict and r["kind"] in messages:
        check(
            "sell" in u["rights"]
            and r["gate"]
            == contact_gate(c, b, r["kind"], Content.model_validate(r["content"])),
            "Contact changed. Prepare a fresh draft.",
            403,
        )
    return r


@router.post("/edit")
def edit(d: Edit, session: Session):
    c, u = access(session)
    authorised(u, True)
    r = get(c, u, d.doc)
    check(
        d.version == r["version"]
        and not r["archived"]
        and r["state"] not in ("ISSUED", "ACCEPTED", "DECLINED", "CANCELLED"),
        "Duplicate final documents or refresh the version",
        409,
    )
    body = Content.model_validate(d.model_dump(exclude={"doc", "version"}))
    snap = snapshot(c, u, business(c, u, r["bid"]), r["kind"], body)
    save(c, u, d.doc, d.version + 1, snap)
    audit(c, u, "Revision", r["bid"], document=d.doc, version=d.version + 1)


class Decision(Input):
    doc: ID
    version: ID
    state: Literal[
        "PENDING_APPROVAL",
        "APPROVED",
        "REVISION",
        "REJECTED",
        "ISSUED",
        "ACCEPTED",
        "DECLINED",
        "CANCELLED",
    ]
    comment: Reason
    reviewer: ID | None = None


@router.post("/decision")
def decide(d: Decision, session: Session):
    c, u = access(session)
    r = get(c, u, d.doc, strict=d.state not in ("CANCELLED", "REJECTED", "REVISION"))
    check(
        not r["archived"] and r["version"] == d.version, "Refresh current version", 409
    )
    transitions = {
        "DRAFT": ["PENDING_APPROVAL", "CANCELLED"],
        "PENDING_APPROVAL": ["APPROVED", "REVISION", "REJECTED", "CANCELLED"],
        "APPROVED": ["ISSUED", "CANCELLED"],
        "ISSUED": ["ACCEPTED", "DECLINED", "CANCELLED"],
    }
    check(d.state in transitions.get(r["state"], []), "Invalid decision sequence", 409)
    if d.state == "PENDING_APPROVAL":
        authorised(u, True)
        check(d.reviewer, "Assign a reviewer", 400)
        reviewer = permission(c, d.reviewer)
        authorised(reviewer)
        check(
            "approve" in reviewer["rights"]
            and (r["kind"] not in messages or "sell" in reviewer["rights"])
        )
        business(c, reviewer, r["bid"])
        check(
            r["kind"] != "Quotation" or r["content"]["items"],
            "Add quotation lines before review",
            400,
        )
        c.exec_driver_sql(
            "update studio set reviewer=? where doc=?", (d.reviewer, d.doc)
        )
        task(
            c,
            r["bid"],
            d.reviewer,
            "Review " + r["number"],
            "Review",
            int(datetime.now(zone).timestamp()) + 86400,
            origin="review:" + r["number"],
        )
    else:
        check(
            "approve" in u["rights"]
            and (d.state == "CANCELLED" or u["id"] == r["reviewer"])
        )
        if d.state == "APPROVED":
            check(
                not r["warnings"] and "To be confirmed" not in r["content"]["body"],
                "Resolve incomplete sections and resource warnings before approval",
                409,
            )
    c.exec_driver_sql("update studio set state=? where doc=?", (d.state, d.doc))
    if r["state"] == "PENDING_APPROVAL":
        close_reminder(c, d.doc, d.version, d.state != "CANCELLED")
    action(c, u, d.doc, d.version, d.state, d.comment)
    audit(c, u, "Document " + d.state, r["bid"], document=d.doc, version=d.version)


class Archive(Input):
    doc: ID
    archived: bool
    retain: date | None = None


@router.post("/archive")
def archive(d: Archive, session: Session):
    c, u = access(session, "approve")
    r = get(c, u, d.doc, strict=False)
    c.exec_driver_sql(
        "update studio set archived=?,retain=? where doc=?",
        (d.archived, d.retain.isoformat() if d.retain else None, d.doc),
    )
    audit(
        c,
        u,
        "Archive" if d.archived else "Restore",
        r["bid"],
        document=d.doc,
        retain=d.retain,
    )


@router.get("/vault")
def vault(
    session: Session,
    q: str = "",
    bid: int = 0,
    pending: bool = False,
    archived: bool = False,
    offset: int = Query(0, ge=0, le=100000000),
):
    c, u = access(session)
    authorised(u)
    check(0 <= bid < 2**63, "Invalid business", 400)
    expire(c)
    return rows(
        c,
        """select s.*,d.bid,d.kind,d.created,b.name from studio s join document d on d.id=s.doc join business b on b.id=d.bid join sales_opportunity o on o.bid=b.id left join client l on l.bid=b.id where (?=0 or o.rep=? or l.manager=?) and (?=0 or d.bid=?) and (?=0 or (s.reviewer=? and s.state='PENDING_APPROVAL')) and s.archived=? and instr(lower(b.name||' '||d.kind||' '||d.id||' '||s.state),lower(?)) order by s.doc desc limit 50 offset ?""",
        scope(u),
        u["id"],
        u["id"],
        bid,
        bid,
        pending,
        u["id"],
        archived,
        q,
        offset,
    )


@router.get("/read")
def read(doc: int, session: Session, version: int | None = None):
    c, u = access(session)
    r = get(c, u, doc, version)
    return dict(
        **r,
        history=rows(
            c,
            "select version,actor,state,comment,created from doc_action where doc=? order by id desc",
            doc,
        ),
    )


def download(c, u, doc, fmt, version=None):
    r = get(c, u, doc, version)
    check(not r["archived"], "Restore before exporting", 409)
    if r["kind"] in messages:
        check(
            r["state"]
            not in ("CANCELLED", "REJECTED", "SUPERSEDED", "EXPIRED", "DECLINED"),
            "Communication no longer current",
            409,
        )
    with worker:
        payload = export(r, fmt)
    audit(
        c,
        u,
        "Document export",
        r["bid"],
        document=doc,
        version=r["edition"],
        format=fmt,
    )
    return Response(
        payload,
        media_type={"html": "text/html", "pdf": "application/pdf", "txt": "text/plain"}[
            fmt
        ],
        headers={
            "Content-Disposition": f'attachment; filename="{r["number"]}.{fmt}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/export")
def exported(
    doc: int,
    fmt: Literal["pdf", "html", "txt"],
    session: Session,
    version: int | None = None,
):
    c, u = access(session)
    return download(c, u, doc, fmt, version)
