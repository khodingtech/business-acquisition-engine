import csv
import io
import re
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import Query, Response
from pydantic import Field

from backend.db import log, rows
from backend.team import Session, access, audit, check, router
from intelligence.commercial import ID, Input, Money, Reason, cents, last
from intelligence.score import calculate

closed = ("Closed won", "Closed lost", "Disqualified", "Dormant", "Active client")
activities = "Telephone call|Email draft|Email sent manually|Meeting|Business visit|Research activity|Proposal preparation|Negotiation|Follow-up|Customer response|Internal note|Feedback|Complaint|Service issue".split(
    "|"
)
checklist = [
    "Confirm customer acceptance",
    "Confirm agreed scope",
    "Confirm pricing",
    "Confirm communication channels",
    "Confirm payment arrangements",
    "Assign responsible team member",
    "Record required customer assets",
    "Schedule kickoff meeting",
    "Confirm delivery milestones",
]
zone = ZoneInfo("Africa/Johannesburg")
Priority = Literal["Normal", "High", "Urgent"]


def epoch(t):
    check(
        t.tzinfo is None and 2000 <= t.year <= 2100,
        "Enter local Johannesburg time",
        400,
    )
    return int(t.replace(tzinfo=zone).timestamp())


def staff(c, eid):
    check(
        rows(c, "select id from employee where id=? and status='Active'", eid),
        "Choose an active employee",
        400,
    )


def scope(u):
    return 0 if "all" in u["rights"] else u["id"]


def business(c, u, bid):
    r = rows(
        c,
        "select b.*,o.rep,o.archived,o.paused,o.estimate,o.priority,o.decision,o.entered from business b join sales_opportunity o on b.id=o.bid where b.id=? and (?=0 or o.rep=? or exists(select 1 from client where bid=b.id and manager=?))",
        bid,
        scope(u),
        u["id"],
        u["id"],
    )
    check(r, "Record unavailable", 404)
    return r[0]


def stages(c):
    return [r["stage"] for r in rows(c, "select stage from pipeline order by position")]


def blocked(c, bid):
    return bool(rows(c, "select bid from suppression where bid=?", bid))


def permitted(c, bid):
    r = last(c, "lead_review", bid)
    return (
        not blocked(c, bid)
        and not r.get("suppressed")
        and r.get("permission") != "Denied"
        and r.get("preference") != "None"
        and (
            bool(
                r.get("published")
                and r.get("permission") == "Consent"
                and r.get("preference") in ("Phone", "Email")
                and rows(
                    c,
                    "select bid from lead_review where bid=? and created>=datetime('now','-'||(select days from scoring_rule order by version desc limit 1)||' days')",
                    bid,
                )
            )
            or bool(
                rows(
                    c,
                    "select id from channel where bid=? and permission='Consent' and archived=0 and verified is not null",
                    bid,
                )
            )
        )
    )


def pause(c, bid):
    c.exec_driver_sql(
        "update work set state='BLOCKED' where bid=? and kind='Follow-up' and state in ('PENDING','IN_PROGRESS')",
        (bid,),
    )
    c.exec_driver_sql(
        "update job set state='CANCELLED' where bid=? and state in ('PENDING','RUNNING') and (kind='Reminder' or work_id in (select id from work where kind='Follow-up'))",
        (bid,),
    )


def move(c, u, b, to, reason="", offer=None):
    bid = b["id"]
    old = b["stage"]
    check(
        to in stages(c) and not b["archived"], "Invalid stage or archived record", 400
    )
    if old == to:
        return
    check(
        old not in ("Closed won", "Active client") and to != "Active client",
        "Use client onboarding for won business",
        409,
    )
    if old in closed:
        check(
            to == "Researching" and reason, "Reopen to Researching with a reason", 409
        )
    if to in ("Closed lost", "Disqualified"):
        check(reason, "Document the reason in Sales Pipeline", 400)
    if to == "Closed won":
        check(
            "onboard" in u["rights"]
            and rows(
                c,
                "select id from offer where bid=? and id=? and status='Accepted' and reference!=''",
                bid,
                offer,
            ),
            "Accepted offer and conversion permission required",
            409,
        )
    if to in ("Closed lost", "Disqualified"):
        check(
            not rows(c, "select id from offer where bid=? and status='Accepted'", bid),
            "Accepted terms require review",
            409,
        )
    if to in closed:
        pause(c, bid)
    audit(
        c,
        u,
        "Stage",
        bid,
        previous=old,
        stage=to,
        reason=reason,
        offer=offer,
        seconds=c.exec_driver_sql(
            "select unixepoch()-unixepoch(?)", (b["entered"],)
        ).scalar(),
    )
    c.exec_driver_sql("update business set stage=? where id=?", (to, bid))
    c.exec_driver_sql(
        "update sales_opportunity set entered=current_timestamp where bid=?", (bid,)
    )
    log(c, bid, "Stage", old + " → " + to)
    calculate(c, business(c, u, bid))


class Stage(Input):
    name: str = Field(min_length=2, max_length=60, pattern=r"^[A-Za-z][a-zA-Z0-9 -]+$")


@router.post("/stage")
def add_stage(d: Stage, session: Session):
    c, u = access(session, owner=True)
    check(d.name.lower() not in [s.lower() for s in stages(c)], "Existing stage", 400)
    c.exec_driver_sql("insert into pipeline values(?,?)", (d.name, len(stages(c))))
    audit(c, u, "Pipeline stage added", stage=d.name)


class Change(Input):
    bid: ID
    stage: str
    previous: str
    reason: str = Field(default="", max_length=800)
    offer: ID | None = None


@router.post("/move")
def change(d: Change, session: Session):
    c, u = access(session, "sell")
    b = business(c, u, d.bid)
    check(b["stage"] == d.previous, "Stage changed. Refresh first.", 409)
    move(c, u, b, d.stage, d.reason, d.offer)


class Assignment(Input):
    bid: ID
    rep: ID
    priority: Priority
    estimate: Money | None = None
    decision: date | None = None
    archived: bool = False
    paused: bool = False


@router.post("/assign")
def assign(d: Assignment, session: Session):
    c, u = access(session, "sell")
    b = business(c, u, d.bid)
    check(d.rep == b["rep"] or "assign" in u["rights"])
    staff(c, d.rep)
    if d.paused or d.archived:
        pause(c, d.bid)
    val = cents(d.estimate) if d.estimate is not None else None
    check("prices" in u["rights"] or val is None)
    c.exec_driver_sql(
        "update sales_opportunity set rep=?,priority=?,estimate=?,decision=?,archived=?,paused=? where bid=?",
        (
            d.rep,
            d.priority,
            val if "prices" in u["rights"] else b["estimate"],
            str(d.decision) if d.decision else None,
            d.archived,
            d.paused,
            d.bid,
        ),
    )
    audit(
        c,
        u,
        "Assigned" if b["rep"] != d.rep else "Opportunity edited",
        d.bid,
        rep=d.rep,
        priority=d.priority,
        archived=d.archived,
        paused=d.paused,
    )


class Contact(Input):
    bid: ID
    id: ID | None = None
    label: Reason
    phone: str = Field(default="", max_length=30)
    email: str = Field(default="", max_length=200)
    preference: Literal["Email", "Phone", "WhatsApp", "SMS", "In-person", "None"]
    source: Reason
    verified: date | None = None
    permission: Literal["Unknown", "Consent", "Denied", "Opt-out"]
    proof: str = Field(default="", max_length=300)
    archived: bool = False


@router.post("/contact")
def contact(d: Contact, session: Session):
    c, u = access(session, "research")
    business(c, u, d.bid)
    phone = re.sub(r"[ ()-]", "", d.phone)
    if phone.startswith("0"):
        phone = "+27" + phone[1:]
    email = d.email.lower()
    check(
        (phone or email)
        and (not phone or re.fullmatch(r"\+[1-9]\d{7,14}", phone))
        and (not email or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)),
        "Check public business phone or email",
        400,
    )
    check(
        not d.verified or d.verified <= datetime.now(zone).date(),
        "Verification cannot be in future",
        400,
    )
    check(
        d.permission != "Consent"
        or (
            d.proof
            and d.verified
            and (
                (d.preference == "Email" and email)
                or (
                    d.preference in ("Phone", "WhatsApp", "SMS")
                    and phone
                    or d.preference == "In-person"
                    and (email or phone)
                )
            )
        ),
        "Consent requires dated verification, channel and reference",
        400,
    )
    check(
        not rows(
            c,
            "select id from channel where bid=? and id!=? and ((phone!='' and phone=?) or (email!='' and email=?))",
            d.bid,
            d.id or 0,
            phone,
            email,
        ),
        "Duplicate channel",
        409,
    )
    values = (
        d.label,
        phone,
        email,
        d.preference,
        d.source,
        d.verified.isoformat() if d.verified else None,
        d.permission,
        d.proof,
        d.archived,
        d.bid,
    )
    if d.id:
        check(
            c.exec_driver_sql(
                "update channel set label=?,phone=?,email=?,preference=?,source=?,verified=?,permission=?,proof=?,archived=? where bid=? and id=?",
                (*values, d.id),
            ).rowcount,
            "Unknown contact",
            404,
        )
        cid = d.id
    else:
        cid = c.exec_driver_sql(
            "insert into channel(label,phone,email,preference,source,verified,permission,proof,archived,bid) values(?,?,?,?,?,?,?,?,?,?)",
            values,
        ).lastrowid
    if d.permission in ("Denied", "Opt-out") or d.preference == "None":
        c.exec_driver_sql("insert or ignore into suppression(bid) values(?)", (d.bid,))
        pause(c, d.bid)
        calculate(c, business(c, u, d.bid))
    if not permitted(c, d.bid):
        pause(c, d.bid)
    audit(
        c,
        u,
        "Contact reviewed",
        d.bid,
        channel=cid,
        permission=d.permission,
        archived=d.archived,
    )
    return cid


class Ref(Input):
    bid: ID
    id: ID


@router.post("/erase")
def erase(d: Ref, session: Session):
    c, u = access(session, owner=True)
    check(
        c.exec_driver_sql(
            "delete from channel where bid=? and id=?", (d.bid, d.id)
        ).rowcount,
        "Missing contact",
        404,
    )
    if not permitted(c, d.bid):
        pause(c, d.bid)
    audit(c, u, "Contact erased", d.bid, channel=d.id)


@router.post("/release")
def release(d: Ref, session: Session):
    c, u = access(session, owner=True)
    check(
        rows(
            c,
            "select id from channel where bid=? and id=? and permission='Consent' and archived=0 and proof!='' and verified>=date((select created from suppression where bid=?),'+2 hours')",
            d.bid,
            d.id,
            d.bid,
        )
        and not rows(
            c,
            "select id from channel where bid=? and (permission in ('Denied','Opt-out') or preference='None')",
            d.bid,
        ),
        "Resolve restrictions and verify renewed consent first",
        409,
    )
    c.exec_driver_sql("delete from suppression where bid=?", (d.bid,))
    audit(c, u, "Suppression lifted", d.bid, channel=d.id)
    calculate(c, business(c, u, d.bid))


def schedule(c, bid, wid, due):
    c.exec_driver_sql(
        "insert into job(bid,kind,note,due,work_id,request) values(?,'Task','Internal reminder',?,?,lower(hex(randomblob(16))))",
        (bid, due, wid),
    )


def task(
    c, bid, eid, title, kind, due, priority="Normal", dep=None, interval=0, origin=None
):
    if kind == "Follow-up":
        check(
            bid
            and permitted(c, bid)
            and not rows(
                c,
                "select bid from sales_opportunity join business on business.id=bid where bid=? and (paused or archived or stage in ('Closed won','Closed lost','Dormant','Disqualified','Active client'))",
                bid,
            ),
            "Follow-up blocked. Verify consent and open status.",
            409,
        )
    wid = c.exec_driver_sql(
        "insert into work(bid,employee,title,kind,due,priority,dependency,interval,origin) values(?,?,?,?,?,?,?,?,?)",
        (bid, eid, title, kind, due, priority, dep, interval, origin),
    ).lastrowid
    schedule(c, bid, wid, due)
    return wid


class Task(Input):
    bid: ID | None = None
    employee: ID
    title: Reason
    kind: Literal["Task", "Meeting", "Follow-up", "Review", "Proposal expiry"] = "Task"
    due: datetime
    priority: Priority = "Normal"
    dependency: ID | None = None
    interval: int = Field(default=0, ge=0, le=365)


@router.post("/task")
def create_task(d: Task, session: Session):
    c, u = access(session, "tasks")
    if d.bid:
        business(c, u, d.bid)
    check(d.employee == u["id"] or "assign" in u["rights"])
    staff(c, d.employee)
    if d.dependency:
        check(
            rows(
                c,
                "select id from work where id=? and bid is ? and (employee=? or ?=0)",
                d.dependency,
                d.bid,
                u["id"],
                scope(u),
            ),
            "Invalid dependency",
            400,
        )
    wid = task(
        c,
        d.bid,
        d.employee,
        d.title,
        d.kind,
        epoch(d.due),
        d.priority,
        d.dependency,
        d.interval,
    )
    audit(c, u, "Task created", d.bid, task=wid, employee=d.employee)
    return wid


class Progress(Input):
    id: ID
    state: Literal["PENDING", "BLOCKED", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
    due: datetime | None = None


@router.post("/progress")
def progress(d: Progress, session: Session):
    c, u = access(session, "tasks")
    found = rows(
        c,
        "select * from work where id=? and (employee=? or ?=1)",
        d.id,
        u["id"],
        int("assign" in u["rights"] and "all" in u["rights"]),
    )
    check(found, "Task unavailable", 404)
    w = found[0]
    check(
        w["kind"] != "Onboarding" or d.state != "CANCELLED",
        "Use Blocked for incomplete checklist items",
        409,
    )
    if w["state"] in ("COMPLETED", "CANCELLED"):
        check(w["state"] == d.state, "Task already closed", 409)
        return
    if d.state in ("IN_PROGRESS", "COMPLETED") and w["dependency"]:
        check(
            rows(
                c,
                "select id from work where id=? and state='COMPLETED'",
                w["dependency"],
            ),
            "Finish prerequisite first",
            409,
        )
    if w["kind"] == "Follow-up" and d.state not in ("BLOCKED", "CANCELLED"):
        check(
            permitted(c, w["bid"])
            and not rows(
                c,
                "select bid from sales_opportunity join business on business.id=bid where bid=? and (paused or archived or stage in ('Closed won','Closed lost','Dormant','Disqualified','Active client'))",
                w["bid"],
            ),
            "Communication paused",
            409,
        )
    due = epoch(d.due) if d.due else w["due"]
    c.exec_driver_sql(
        "update job set state='CANCELLED' where work_id=? and state in ('PENDING','RUNNING')",
        (d.id,),
    )
    c.exec_driver_sql(
        "update work set state=?,due=?,notified=0 where id=?", (d.state, due, d.id)
    )
    if d.state in ("PENDING", "IN_PROGRESS"):
        schedule(c, w["bid"], d.id, due)
    if d.state == "COMPLETED" and w["interval"]:
        step = w["interval"] * 86400
        now = c.exec_driver_sql("select unixepoch()").scalar()
        task(
            c,
            w["bid"],
            w["employee"],
            w["title"],
            w["kind"],
            due + step * max(1, (now - due) // step + 1),
            w["priority"],
            interval=w["interval"],
            origin="repeat:" + str(d.id),
        )
    audit(c, u, "Task " + d.state, w["bid"], task=d.id, due=due)


class Activity(Input):
    bid: ID
    kind: str
    occurred: datetime
    duration: int = Field(default=0, ge=0, le=1440)
    notes: Reason
    outcome: str = ""
    reference: str = ""
    next_action: str = ""
    follow: datetime | None = None


@router.post("/activity")
def activity(d: Activity, session: Session):
    c, u = access(session)
    business(c, u, d.bid)
    check(
        "sell" in u["rights"]
        or (
            "research" in u["rights"]
            and d.kind in ("Research activity", "Internal note")
        )
    )
    check(
        d.kind in activities and epoch(d.occurred) <= datetime.now(zone).timestamp(),
        "Record past activities only",
        400,
    )
    if d.follow:
        check(
            "tasks" in u["rights"] and d.next_action,
            "Follow-up needs an action and task permission",
            400,
        )
        task(c, d.bid, u["id"], d.next_action, "Follow-up", epoch(d.follow))
    audit(c, u, "Activity", d.bid, **d.model_dump(exclude={"bid"}))


class Offer(Input):
    bid: ID
    kind: Literal["Initial", "Counteroffer", "Revision", "Discount request"]
    amount: Money
    discount: Money = 0
    months: int = Field(ge=1, le=120)
    scope: Reason
    terms: Reason
    expiry: date


@router.post("/offer")
def propose(d: Offer, session: Session):
    c, u = access(session, "prices")
    b = business(c, u, d.bid)
    check("sell" in u["rights"] and not b["archived"] and b["stage"] not in closed)
    check(
        d.discount <= d.amount and d.expiry >= datetime.now(zone).date(),
        "Invalid discount or expiry",
        400,
    )
    oid = c.exec_driver_sql(
        "insert into offer(bid,actor,kind,cents,months,scope,terms,expiry) values(?,?,?,?,?,?,?,?)",
        (
            d.bid,
            u["id"],
            d.kind,
            cents(d.amount - d.discount),
            d.months,
            d.scope,
            d.terms,
            str(d.expiry),
        ),
    ).lastrowid
    task(
        c,
        d.bid,
        b["rep"],
        f"Review offer #{oid}",
        "Review",
        epoch(datetime.combine(d.expiry, datetime.min.time())),
        "High",
        origin="offer:" + str(oid),
    )
    audit(
        c,
        u,
        "Offer proposed",
        d.bid,
        offer=oid,
        discount=cents(d.discount),
        amount=cents(d.amount),
    )
    return oid


class Decision(Ref):
    status: Literal["Approved", "Accepted", "Rejected"]
    reference: Reason


@router.post("/decision")
def decide(d: Decision, session: Session):
    c, u = access(session, "approve")
    b = business(c, u, d.bid)
    check(not b["archived"] and b["stage"] not in closed)
    check(
        c.exec_driver_sql(
            "update offer set status=?,reference=? where id=? and bid=? and status in ('Proposed','Approved') and (status=? or ?='Rejected') and (expiry>=date('now','+2 hours') or ?='Rejected') and not exists(select 1 from offer where bid=? and status='Accepted')",
            (
                d.status,
                d.reference,
                d.id,
                d.bid,
                "Approved" if d.status == "Accepted" else "Proposed",
                d.status,
                d.status,
                d.bid,
            ),
        ).rowcount,
        "Check expiry, approval sequence and prior acceptance",
        409,
    )
    audit(c, u, "Offer " + d.status, d.bid, offer=d.id, reference=d.reference)


class Onboard(Ref):
    manager: ID
    start: date
    renewal: date
    handover: Reason
    approved: Literal[True]


@router.post("/onboard")
def onboard(d: Onboard, session: Session):
    c, u = access(session, "onboard")
    b = business(c, u, d.bid)
    check(
        b["stage"] == "Closed won"
        and d.start < d.renewal
        and rows(
            c,
            "select id from offer where bid=? and id=? and status='Accepted'",
            d.bid,
            d.id,
        ),
        "Close with an accepted offer and verify dates",
        409,
    )
    staff(c, d.manager)
    if rows(c, "select bid from client where bid=?", d.bid):
        check(
            rows(c, "select bid from client where bid=? and offer=?", d.bid, d.id),
            "Already onboarded",
            409,
        )
        return d.bid
    c.exec_driver_sql(
        "insert into client(bid,offer,manager,start,renewal,handover) values(?,?,?,?,?,?)",
        (d.bid, d.id, d.manager, str(d.start), str(d.renewal), d.handover),
    )
    for i, title in enumerate(checklist + ["Review renewal"]):
        when = d.start if i < len(checklist) else d.renewal
        task(
            c,
            d.bid,
            d.manager,
            title,
            "Onboarding" if i < len(checklist) else "Renewal",
            epoch(datetime.combine(when, datetime.min.time())),
            origin=f"client:{d.bid}:{i}",
        )
    audit(c, u, "Client created", d.bid, offer=d.id, manager=d.manager)
    return d.bid


class Retention(Input):
    bid: ID
    status: Literal["ACTIVE", "PAUSED", "AT_RISK", "COMPLETED", "CANCELLED"]
    reason: Reason


@router.post("/client")
def client(d: Retention, session: Session):
    c, u = access(session, "onboard")
    business(c, u, d.bid)
    if d.status == "ACTIVE":
        check(
            not rows(
                c,
                "select id from work where bid=? and kind='Onboarding' and state!='COMPLETED'",
                d.bid,
            ),
            "Complete checklist first",
            409,
        )
    check(
        c.exec_driver_sql(
            "update client set status=? where bid=?", (d.status, d.bid)
        ).rowcount,
        "Missing client",
        404,
    )
    audit(c, u, "Client " + d.status, d.bid, reason=d.reason)


@router.get("/board")
def board(
    session: Session,
    q: str = "",
    stage: str = "",
    rep: int = 0,
    priority: str = "",
    archive: bool = False,
    clients: bool = False,
    offset: int = Query(0, ge=0, le=100000000),
):
    c, u = access(session)
    check(0 <= rep < 2**63, "Invalid representative", 400)
    sql = """from business b join sales_opportunity o on o.bid=b.id left join client l on l.bid=b.id left join lead_snapshot s on s.bid=b.id where (?=0 or o.rep=? or l.manager=?) and (?=0 or o.rep=?) and (?='' or stage=?) and (?='' or priority=?) and (?=0 or l.bid is not null) and o.archived=? and instr(lower(b.name||' '||coalesce(b.industry,'')||' '||coalesce(b.town,'')||' '||coalesce(b.location,'')),lower(?))"""
    args = (
        scope(u),
        u["id"],
        u["id"],
        rep,
        rep,
        stage,
        stage,
        priority,
        priority,
        clients,
        archive,
        q,
    )
    data = rows(
        c,
        "select b.id,b.name,b.stage,b.industry,b.location,o.*,l.status,cast((unixepoch()-unixepoch(o.entered))/86400 as int) days,json_extract(s.data,'$.state') qualification,json_extract(s.data,'$.score') score,json_extract(s.data,'$.value') package "
        + sql
        + " order by case o.priority when 'Urgent' then 0 when 'High' then 1 else 2 end,score desc,b.id limit 50 offset ?",
        *args,
        offset,
    )
    for r in data:
        if "prices" not in u["rights"]:
            r.pop("estimate")
            r.pop("package")
    return dict(
        rows=data,
        total=c.exec_driver_sql("select count(*) " + sql, args).scalar(),
        stages=stages(c),
        activities=activities,
        staff=rows(
            c,
            "select id,login from employee where status='Active' and (? or id=?)",
            int("assign" in u["rights"] or "onboard" in u["rights"]),
            u["id"],
        ),
    )


@router.get("/profile")
def profile(bid: int, session: Session, offset: int = Query(0, ge=0, le=100000000)):
    c, u = access(session)
    check(0 < bid < 2**63, "Bad ID", 400)
    b = business(c, u, bid)
    perms = u["rights"]
    data = dict(
        business=b,
        restricted=blocked(c, bid),
        allowed=permitted(c, bid),
        channels=[],
        offers=[],
        client=rows(
            c, "select bid,status,renewal,start,manager from client where bid=?", bid
        ),
        timeline=[],
        documents=[],
    )
    if "research" in perms or "sell" in perms:
        data["channels"] = rows(c, "select * from channel where bid=?", bid)
    else:
        b.pop("contact", None)
    if "prices" in perms:
        data["offers"] = rows(
            c, "select * from offer where bid=? order by id desc", bid
        )
    else:
        b.pop("estimate")
    if "onboard" in perms and data["client"]:
        data["client"] = rows(c, "select * from client where bid=?", bid)
    if "finance" in perms:
        data["documents"] = rows(
            c, "select id,kind,cents,created from document where bid=?", bid
        )
        data["payments"] = rows(
            c,
            "select p.id,p.invoice,p.cents,p.created from payment p join document d on p.invoice=d.id where d.bid=?",
            bid,
        )
    elif "sell" in perms:
        data["documents"] = rows(
            c,
            "select id,kind,created from document where bid=? and kind!='Invoice'",
            bid,
        )
    data["sources"] = rows(
        c,
        "select source,observed from attribution where bid=? order by id desc limit 50",
        bid,
    )
    if "finance" in perms:
        data["billing"] = rows(
            c,
            "select count(*) invoices, sum(cents) invoiced, (select sum(p.cents) from payment p join document d on d.id=p.invoice where d.bid=?) paid from document where bid=? and kind='Invoice'",
            bid,
            bid,
        )
    data["timeline"] = rows(
        c,
        """select created,kind,detail,actor from sales_event where bid=? union all select created,kind,detail,null from activity where bid=? order by created desc limit 50 offset ?""",
        bid,
        bid,
        offset,
    )
    for e in data["timeline"]:
        if u["id"] != 1 and not (
            e["kind"] in ("Activity", "Stage") and "sell" in perms
        ):
            e.pop("detail")
    data["matches"] = rows(
        c,
        "select s.name,m.decision,m.evidence from service_match m join service s on m.sid=s.id where m.bid=? and current=1",
        bid,
    )
    data["audits"] = rows(
        c,
        "select id,state,finished from audit where bid=? order by id desc limit 50",
        bid,
    )
    data["lead"] = {
        k: v
        for k, v in last(c, "lead_snapshot", bid).items()
        if k in ["state", "score", "confidence", "action", "coverage", "reasons"]
    }
    return data


@router.get("/tasks")
def tasks(
    session: Session,
    bid: int = 0,
    mine: bool = False,
    offset: int = Query(0, ge=0, le=100000000),
    history: bool = False,
):
    c, u = access(session, "tasks")
    check(0 <= bid < 2**63, "Bad ID", 400)
    if bid:
        business(c, u, bid)
    return rows(
        c,
        "select *,due<unixepoch() and state not in ('COMPLETED','CANCELLED') overdue from work where (?=0 or employee=?) and (?=0 or bid=?) and (state in ('COMPLETED','CANCELLED'))=? order by due,id limit 50 offset ?",
        int(mine or bool(scope(u)) or "assign" not in u["rights"]),
        u["id"],
        bid,
        bid,
        history,
        offset,
    )


def metrics(c, start, end):
    data = {}

    def count(label, sql, *args):
        data[label] = c.exec_driver_sql(sql, args).scalar()

    period = "date(b.created,'+2 hours') between ? and ?"
    base = (
        " from business b join sales_opportunity o on b.id=o.bid where archived=0 and "
        + period
    )
    opened = (
        base
        + " and stage not in ('Closed won','Active client','Closed lost','Disqualified','Dormant')"
    )
    for label, expr in [
        ("Open", "count(*)"),
        ("Estimated pipeline (cents)", "coalesce(sum(estimate),0)"),
        ("Unpriced open", "count(*)-count(estimate)"),
    ]:
        count(label, "select " + expr + opened, start, end)
    count("New opportunities", "select count(*)" + base, start, end)
    count(
        "Qualified leads",
        "select count(*)"
        + base
        + " and exists(select 1 from lead_snapshot s where s.bid=b.id and json_extract(s.data,'$.state') in ('Qualified','High-priority opportunity','Ready for proposal review'))",
        start,
        end,
    )
    for key in ["stage", "rep", "industry", "location"]:
        for r in rows(
            c,
            "select " + key + " label,count(*) n" + base + " group by " + key,
            start,
            end,
        ):
            data[key + " · " + (str(r["label"] or "Unknown"))] = r["n"]
    won = sum(data.get("stage · " + k, 0) for k in ["Closed won", "Active client"])
    lost = data.get("stage · Closed lost", 0)
    data.update(Won=won, Lost=lost)
    data["Won % of won + lost"] = (
        round(100 * won / (won + lost), 2) if won + lost else None
    )
    count(
        "Mean completed stage hours",
        "select round(avg(json_extract(detail,'$.seconds'))/3600,2) from sales_event b where kind='Stage' and "
        + period,
        start,
        end,
    )
    count(
        "Mean days to win",
        "select round(avg(julianday(e.created)-julianday(b.created)),2) from sales_event e join business b on b.id=e.bid where e.kind='Stage' and json_extract(e.detail,'$.stage')='Closed won' and "
        + period,
        start,
        end,
    )
    for name, sql in [
        ("Invoiced", "document b where kind='Invoice' and "),
        ("Received", "payment b where "),
    ]:
        count(
            name + " (cents)",
            "select coalesce(sum(cents),0) from " + sql + period,
            start,
            end,
        )
    count(
        "Accepted offers (cents)",
        "select coalesce(sum(o.cents),0) from offer o join sales_event b on json_extract(b.detail,'$.offer')=o.id where b.kind='Offer Accepted' and "
        + period,
        start,
        end,
    )
    count(
        "Clients ever activated",
        "select count(distinct bid) from sales_event where kind='Client ACTIVE'",
    )
    count(
        "Previously activated and still in service",
        "select count(*) from client where status in ('ACTIVE','PAUSED','AT_RISK') and exists(select 1 from sales_event e where e.bid=client.bid and e.kind='Client ACTIVE')",
    )
    count("Active clients", "select count(*) from client where status='ACTIVE'")
    count(
        "Outstanding follow-ups",
        "select count(*) from work where kind='Follow-up' and state not in ('CANCELLED','COMPLETED')",
    )
    count(
        "Overdue tasks",
        "select count(*) from work where due<unixepoch() and state not in ('CANCELLED','COMPLETED')",
    )
    return data


@router.get("/analytics")
def analytics(
    session: Session,
    start: date = date(2000, 1, 1),
    end: date = date(2100, 1, 1),
    export: bool = False,
):
    c, u = access(session, "reports")
    check("all" in u["rights"] and "finance" in u["rights"])
    check(start <= end, "Invalid dates", 400)
    data = metrics(c, str(start), str(end))
    if export:
        out = io.StringIO()
        csv.writer(out).writerows([["Measure", "Value"], *data.items()])
        audit(c, u, "Sales report export")
        return Response(out.getvalue(), media_type="text/csv")
    return data


def briefing(c, eid):
    result = {}

    def group(name, sql):
        result[name] = [x[0] for x in c.exec_driver_sql(sql, (eid, eid))]

    for name, condition in [
        ("Today's tasks", "date(due,'unixepoch','+2 hours')=date('now','+2 hours')"),
        (
            "Today's meetings",
            "kind='Meeting' and date(due,'unixepoch','+2 hours')=date('now','+2 hours')",
        ),
        ("Overdue follow-ups", "kind='Follow-up' and due<unixepoch()"),
        ("Renewals within 30 days", "kind='Renewal' and due<=unixepoch()+2592000"),
        ("Internal reminders", "notified=1"),
    ]:
        group(
            name,
            "select id from work where (?=0 or employee=?) and state not in ('COMPLETED','CANCELLED') and "
            + condition,
        )
    for name, condition in [
        (
            "Assigned today",
            "exists(select 1 from sales_event e where e.bid=o.bid and kind='Assigned' and date(e.created,'+2 hours')=date('now','+2 hours'))",
        ),
        ("Priority", "priority!='Normal'"),
        (
            "Pending approval",
            "exists(select 1 from offer f where f.bid=o.bid and status='Proposed')",
        ),
        ("Negotiations", "stage='Negotiating'"),
        (
            "Inactive 14 days",
            "stage not in ('Closed lost','Closed won','Dormant','Disqualified','Active client') and coalesce((select max(created) from sales_event where bid=o.bid),entered)<datetime('now','-14 days')",
        ),
        (
            "Recently closed",
            "stage in ('Closed lost','Closed won') and entered>=datetime('now','-7 days')",
        ),
        (
            "Awaiting onboarding",
            "stage='Closed won' and not exists(select 1 from client where bid=o.bid)",
        ),
    ]:
        group(
            name,
            "select bid from sales_opportunity o join business b on b.id=o.bid where (?=0 or rep=?) and not archived and "
            + condition,
        )
    group(
        "Failed jobs",
        "select id from job where state='FAILED' and (?=0 or work_id in (select id from work where employee=?))",
    )
    return result


@router.get("/brief")
def daily(session: Session, mine: bool = True):
    c, u = access(session)
    return briefing(c, u["id"] if mine or "assign" not in u["rights"] else scope(u))
