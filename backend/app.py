import hashlib
import json
import secrets
import time
from collections import deque
from datetime import datetime
from decimal import Decimal
from threading import Lock
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import httpx
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Path, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from automation.worker import lifespan
from connectors.files import parse, valid_url
from intelligence.score import calculate
from intelligence.site import fetch
from reports.pdf import render

from .db import engine, log, rows

RecordID = Annotated[int, Path(gt=0, le=2**63 - 1)]

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.middleware("http")
async def protect(request, call_next):
    if (
        request.headers.get("origin")
        not in (None, "http://" + request.headers.get("host", ""))
        or int(request.headers.get("content-length", "0")) > 1000000
        or "transfer-encoding" in request.headers
    ):
        return JSONResponse({"detail": "Request rejected"}, 403)
    r = await call_next(request)
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'",
        }
    )
    return r


@app.exception_handler(OperationalError)
async def busy(request, exc):
    return JSONResponse({"detail": "Database unavailable. Retry shortly."}, 503)


def require(ok, message="Invalid input", status=400):
    if not ok:
        raise HTTPException(status, message)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def auth(authorization: str = Header("")):
    with engine.connect() as c:
        require(
            rows(
                c,
                "select id from owner where token=? and expires>unixepoch()",
                digest(authorization),
            ),
            "Sign in again",
            401,
        )


api = APIRouter(prefix="/api", dependencies=[Depends(auth)])


class Credentials(BaseModel):
    agency: str = Field(default="", max_length=100)
    password: str = Field(min_length=12, max_length=256)


@app.get("/setup")
def setup():
    with engine.connect() as c:
        return not rows(c, "select id from owner")


failures = deque(maxlen=6)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": "Invalid fields. Check the required values and formats."}, 422
    )


@app.post("/session")
def session(body: Credentials):
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        owner = rows(c, "select password from owner")
        require(
            len(failures) < 6 or time.monotonic() - failures[0] > 60,
            "Too many attempts. Wait one minute.",
            429,
        )
        h = PasswordHasher()
        if not owner:
            require(body.agency.strip(), "Agency name required")
            c.exec_driver_sql(
                "insert into owner(id,agency,password) values(1,?,?)",
                (body.agency.strip(), h.hash(body.password)),
            )
        else:
            try:
                h.verify(owner[0]["password"], body.password)
            except VerifyMismatchError:
                failures.append(time.monotonic())
                raise HTTPException(401, "Invalid credentials")
        failures.clear()
        token = "Bearer " + secrets.token_urlsafe(32)
        c.exec_driver_sql(
            "update owner set token=?,expires=unixepoch()+28800", (digest(token),)
        )
        return token


@api.post("/logout")
def logout():
    with engine.begin() as c:
        c.exec_driver_sql("update owner set token=null")


@api.get("/breakdown")
def breakdown():
    with engine.connect() as c:
        return rows(
            c,
            "select stage,count(*) as total from business group by stage order by total desc",
        )


@api.get("/overview")
def overview():
    with engine.connect() as c:
        return rows(
            c,
            "select agency,(select count(*) from business) businesses,(select count(*) from business where stage='Qualified') qualified,(select count(*) from job where state='PENDING') pending,coalesce((select sum(cents) from payment),0) received from owner",
        )[0]


class Batch(BaseModel):
    text: str
    save: bool = False


@api.post("/import")
def batch(b: Batch):
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        try:
            records = parse(b.text)
        except (ValueError, TypeError, KeyError, RecursionError):
            raise HTTPException(
                400,
                "Invalid file. Use UTF-8 CSV with name header or a JSON array of objects, maximum 500 rows.",
            )
        seen = set()
        for r in records:
            key = r.pop("identity")
            if (
                not valid_url(r["url"])
                or not r["name"]
                or not key.split("|")[0]
                or max(map(len, r.values())) > 300
            ):
                r["result"] = "Invalid"
            elif key in seen or rows(
                c, "select id from business where identity=?", key
            ):
                r["result"] = "Duplicate"
            else:
                seen.add(key)
                if b.save:
                    bid = c.exec_driver_sql(
                        "insert into business(name,location,industry,contact,url,source,identity) values(?,?,?,?,?,?,?)",
                        (*r.values(), key),
                    ).lastrowid
                    log(c, bid, "Stage", "Discovered")
                r["result"] = "Saved" if b.save else "Ready"
        return records


def business(c, id):
    found = rows(c, "select * from business where id=?", id)
    require(found, "Unknown business", 404)
    return found[0]


@api.get("/business")
def search(q: str = "", offset: int = Query(0, ge=0, le=2147483647)):
    with engine.connect() as c:
        return rows(
            c,
            "select *, (select json_extract(detail,'$.score') from activity where bid=business.id and kind='Score' order by id desc limit 1) as score from business where instr(lower(name||' '||location||' '||industry||' '||stage),lower(?)) order by score desc,id desc limit 50 offset ?",
            q,
            offset,
        )


@api.get("/business/{id}")
def profile(id: RecordID):
    with engine.connect() as c:
        return dict(
            **business(c, id),
            history=rows(
                c, "select * from activity where bid=? order by id desc limit 100", id
            ),
        )


class Permission(BaseModel):
    permitted: bool


audit_lock = Lock()


@api.post("/audit/{id}")
def audit(id: RecordID, p: Permission):
    require(p.permitted, "Permission required")
    with engine.connect() as c:
        url = business(c, id)["url"]
    require(audit_lock.acquire(blocking=False), "An audit is already running", 429)
    try:
        with engine.connect() as c:
            require(
                not rows(
                    c,
                    "select 1 from activity where bid=? and kind='Website' and created>datetime('now','-30 seconds')",
                    id,
                ),
                "Wait 30 seconds between checks",
                429,
            )
        result = fetch(url)
    except (OSError, httpx.HTTPError, httpx.InvalidURL, ValueError):
        result = dict(
            source=url, confidence="Unknown", error="Check failed or URL blocked"
        )
    finally:
        audit_lock.release()
    with engine.begin() as c:
        log(c, id, "Website", json.dumps(result))
        calculate(c, business(c, id))
    return result


class Assessment(BaseModel):
    fit: int | None = Field(None, ge=0, le=100)
    potential: int | None = Field(None, ge=0, le=100)
    region: int | None = Field(None, ge=0, le=100)
    reason: str = Field(min_length=1, max_length=500)


@api.post("/score/{id}")
def score(id: RecordID, a: Assessment):
    with engine.begin() as c:
        b = business(c, id)
        log(c, id, "Assessment", a.model_dump_json())
        return calculate(c, b)


stages = "Discovered|Researching|Qualified|Proposal ready|Contacted|Responded|Negotiating|Closed won|Closed lost|Active client|Dormant|Disqualified".split(
    "|"
)


@api.get("/stages")
def options():
    return stages


class Update(BaseModel):
    stage: str
    note: str = Field(max_length=2000)
    contact: str = Field(max_length=300)


@api.post("/crm/{id}")
def update(id: RecordID, d: Update):
    require(d.stage in stages)
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        b = business(c, id)
        c.exec_driver_sql(
            "update business set stage=?,contact=? where id=?", (d.stage, d.contact, id)
        )
        if b["stage"] != d.stage:
            log(c, id, "Stage", b["stage"] + " → " + d.stage)
        if d.note:
            log(c, id, "Note", d.note)
        if b["contact"] != d.contact:
            log(c, id, "Contact", "Contact updated")
            calculate(c, business(c, id))


class Document(BaseModel):
    kind: Literal["Proposal", "Quotation", "Invoice", "Outreach"]
    body: str = Field(min_length=1, max_length=12000)
    amount: Decimal = Field(default=Decimal(0), ge=0, max_digits=11, decimal_places=2)
    approved: bool = False


@api.post("/document/{id}")
def document(id: RecordID, d: Document):
    require(d.body.strip(), "Document content required")
    require(
        d.kind != "Invoice" or (d.approved and d.amount > 0),
        "Approve invoice and enter a positive total",
    )
    with engine.begin() as c:
        business(c, id)
        number = c.exec_driver_sql(
            "insert into document(bid,kind,body,cents) values(?,?,?,?)",
            (id, d.kind, d.body, int(d.amount * 100)),
        ).lastrowid
        log(c, id, d.kind, "#" + str(number))
        return number


@api.get("/pdf/{number}")
def pdf(number: RecordID):
    with engine.connect() as c:
        d = rows(
            c,
            "select d.*,b.name,o.agency from document d join business b on b.id=d.bid cross join owner o where d.id=?",
            number,
        )
        require(d, "Missing document", 404)
        return Response(render(d[0]), media_type="application/pdf")


class Task(BaseModel):
    kind: Literal["Reminder", "Score"]
    note: str = Field(max_length=500)
    due: datetime
    request: str = Field(min_length=8, max_length=100)


@api.post("/jobs/{id}")
def schedule(id: RecordID, t: Task):
    require(t.due.tzinfo is None and 2000 <= t.due.year <= 2100)
    require(t.note.strip(), "Task note required")
    due = int(t.due.replace(tzinfo=ZoneInfo("Africa/Johannesburg")).timestamp())
    with engine.begin() as c:
        business(c, id)
        inserted = c.exec_driver_sql(
            "insert into job(bid,kind,note,due,request) values(?,?,?,?,?) on conflict(request) do nothing",
            (id, t.kind, t.note, due, t.request),
        )
        if not inserted.rowcount:
            require(
                rows(
                    c,
                    "select id from job where request=? and bid=? and kind=? and note=? and due=?",
                    t.request,
                    id,
                    t.kind,
                    t.note,
                    due,
                ),
                "Request key already used for another task",
                409,
            )


@api.get("/jobs")
def jobs():
    with engine.connect() as c:
        return rows(
            c,
            "select j.*,b.name from job j join business b on b.id=j.bid order by j.updated desc,j.id desc limit 100",
        )


@api.post("/cancel/{id}")
def cancel(id: RecordID):
    with engine.begin() as c:
        require(
            c.exec_driver_sql(
                "update job set state='CANCELLED' where id=? and state='PENDING'", (id,)
            ).rowcount,
            "Only pending tasks can be cancelled",
        )


class Payment(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=11, decimal_places=2)
    reference: str = Field(min_length=1, max_length=100)


@api.get("/ledger")
def ledger():
    with engine.connect() as c:
        return rows(
            c,
            "select d.id,b.name,d.cents,coalesce(sum(p.cents),0) paid from document d join business b on b.id=d.bid left join payment p on p.invoice=d.id where d.kind='Invoice' group by d.id order by d.id desc",
        )


@api.post("/payment/{number}")
def pay(number: RecordID, p: Payment):
    require(p.reference.strip(), "Payment reference required")
    cents = int(p.amount * 100)
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        found = rows(
            c,
            "select bid,cents-coalesce((select sum(cents) from payment where invoice=?),0) balance from document where id=? and kind='Invoice'",
            number,
            number,
        )
        require(
            found and found[0]["balance"] >= cents, "Missing invoice or overpayment"
        )
        require(
            c.exec_driver_sql(
                "insert into payment(invoice,cents,reference) values(?,?,?) on conflict(reference) do nothing",
                (number, cents, p.reference.strip()),
            ).rowcount,
            "Duplicate payment reference",
        )
        log(c, found[0]["bid"], "Payment", f"{cents} cents on invoice #{number}")


app.include_router(api)
app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
