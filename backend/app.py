import hashlib
import secrets
import time
from collections import deque
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Path
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend import sales, studio
from automation.worker import lifespan
from backend.discovery import router as discovery_router
from backend.leads import router as leads_router
from intelligence.commercial import record, last, draft_restricted
from backend.intelligence import router as intelligence_router
from intelligence import execution
from intelligence.inspect_site import inspect as fetch
from intelligence.score import calculate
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
    login: str = Field(default="", max_length=40)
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
        employee = body.login.strip().lower() not in ("", "owner")
        if employee:
            user = rows(
                c,
                "select id,password from employee where id>1 and login=? and status='Active'",
                body.login.strip(),
            )
            if not user:
                failures.append(time.monotonic())
                raise HTTPException(401, "Invalid credentials")
            owner = user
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
        if employee:
            c.exec_driver_sql(
                "update employee set token=?,expires=unixepoch()+28800 where id=?",
                (digest(token), user[0]["id"]),
            )
            sales.audit(c, user[0], "Signed in")
            return token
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


api.include_router(discovery_router)
api.include_router(intelligence_router)
api.include_router(leads_router)


def business(c, id):
    found = rows(c, "select * from business where id=?", id)
    require(found, "Unknown business", 404)
    return found[0]


@api.get("/business/{id}")
def profile(id: RecordID):
    with engine.connect() as c:
        return dict(
            **business(c, id),
            outreach_restricted=sales.blocked(c, id)
            or draft_restricted(last(c, "lead_review", id)),
            sources=rows(
                c,
                "select source,observed from attribution where bid=? order by id desc limit 100",
                id,
            ),
            history=rows(
                c, "select * from activity where bid=? order by id desc limit 100", id
            ),
        )


class Permission(BaseModel):
    permitted: bool


@api.post("/audit/{id}")
def audit(id: RecordID, p: Permission):
    require(p.permitted, "Permission required")
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        b = business(c, id)
        require(b["url"], "Register a website first")
        require(
            not rows(
                c,
                "select id from audit where bid=? and (state in ('PENDING','RUNNING') or created>datetime('now','-30 seconds'))",
                id,
            ),
            "Active or recent audit. Wait 30 seconds.",
            429,
        )
        aid = execution.create(c, b)
    return execution.execute(aid, fetch)


class Assessment(BaseModel):
    fit: int | None = Field(None, ge=0, le=100)
    potential: int | None = Field(None, ge=0, le=100)
    region: int | None = Field(None, ge=0, le=100)
    reason: str = Field(min_length=1, max_length=500)


@api.post("/score/{id}")
def score(id: RecordID, a: Assessment):
    require(a.reason.strip(), "Assessment rationale required")
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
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

    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        user = dict(id=1, rights=["all", "onboard"])
        b = sales.business(c, user, id)
        if b["stage"] != d.stage:
            sales.move(c, user, b, d.stage, d.note.strip())
        c.exec_driver_sql(
            "update business set stage=?,contact=? where id=?", (d.stage, d.contact, id)
        )
        if d.note:
            log(c, id, "Note", d.note)
        if b["contact"] != d.contact:
            log(c, id, "Contact", "Contact updated")
            if not sales.permitted(c, id):
                sales.pause(c, id)
        if b["stage"] != d.stage or b["contact"] != d.contact:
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
        c.exec_driver_sql("begin immediate")
        b = business(c, id)
        if d.kind == "Outreach":
            review = last(c, "lead_review", id)
            require(
                not sales.blocked(c, id) and not draft_restricted(review),
                "Outreach blocked by contact restrictions",
                403,
            )
        number = c.exec_driver_sql(
            "insert into document(bid,kind,body,cents) values(?,?,?,?)",
            (id, d.kind, d.body, int(d.amount * 100)),
        ).lastrowid
        log(c, id, d.kind, "#" + str(number))
        if d.kind == "Proposal":
            record(c, "Prepared", dict(proposal=number), id)
            calculate(c, b)
        return number


@app.get("/api/preparation/{number}", dependencies=[Depends(auth)])
def preparation(number: RecordID):
    with engine.connect() as c:
        d = rows(
            c, "select bid,body from document where id=? and kind='Outreach'", number
        )
        require(
            d
            and not sales.blocked(c, d[0]["bid"])
            and not draft_restricted(last(c, "lead_review", d[0]["bid"])),
            "Internal notes unavailable",
            403,
        )
        return d[0]["body"]


@api.get("/pdf/{number}")
def pdf(number: RecordID):
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        if rows(c, "select doc from studio where doc=?", number):
            return studio.download(c, studio.permission(c, 1), number, "pdf")
        d = rows(
            c,
            "select d.*,b.name,o.agency from document d join business b on b.id=d.bid cross join owner o where d.id=?",
            number,
        )
        require(d, "Missing document", 404)
        require(
            d[0]["kind"] != "Outreach",
            "Use Document Studio with a verified channel",
            403,
        )
        if d[0]["kind"] != "Invoice":
            d[0]["kind"] += " · Internal draft"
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
        c.exec_driver_sql("begin immediate")
        business(c, id)
        if t.kind == "Reminder":
            require(
                not sales.blocked(c, id)
                and not draft_restricted(last(c, "lead_review", id))
                and not rows(
                    c,
                    "select bid from sales_opportunity join business on business.id=bid where bid=? and (paused or archived or stage in ('Closed won','Closed lost','Dormant','Disqualified','Active client'))",
                    id,
                ),
                "Reminders paused",
                409,
            )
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
            "select j.*,coalesce(b.name,f.url,j.kind) name from job j left join business b on b.id=j.bid left join feed f on f.id=j.feed_id order by j.updated desc,j.id desc limit 100",
        )


@api.post("/cancel/{id}")
def cancel(id: RecordID):
    with engine.begin() as c:
        c.exec_driver_sql("begin immediate")
        aid = c.exec_driver_sql("select id from audit where job=?", (id,)).scalar()
        if aid:
            require(execution.cancel(c, aid), "Audit already finished")
            return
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
app.include_router(sales.router)
app.include_router(studio.router)
app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
