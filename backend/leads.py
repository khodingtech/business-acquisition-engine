import csv
import io
import json
from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Path, Response
from pydantic import Field, model_validator

from backend.db import engine, rows
from intelligence.briefing import briefing, leads
from intelligence.commercial import (
    ID,
    TEMPLATES,
    Input,
    Money,
    Package,
    Percent,
    Reason,
    Service,
    catalogue,
    last,
    record,
    validate_catalogue,
    valuation,
)
from intelligence.qualification import STATES, recommendations
from intelligence.rules import RULES
from intelligence.score import calculate, refresh, rule

router = APIRouter(prefix="/leads")
Key = Annotated[int, Path(gt=0, lt=2**63)]


def ensure(ok, msg):
    if not ok:
        raise HTTPException(400, msg)


def get(c, bid):
    b = rows(c, "select * from business where id=?", bid)
    if not b:
        raise HTTPException(404, "Business missing")
    return b[0]


def encode(data):
    return json.dumps(data, ensure_ascii=False)


def start(c):
    c.exec_driver_sql("begin immediate")


class Weights(Input):
    weights: dict[str, Percent]
    days: int = Field(ge=1, le=365)
    reason: Reason


@router.post("/rules")
def rules(d: Weights):
    with engine.begin() as c:
        start(c)
        ensure(
            d.weights.keys() == rule(c)["weights"].keys()
            and sum(d.weights.values()) == 100,
            "Five weights must total 100",
        )
        version = c.exec_driver_sql(
            "insert into scoring_rule(weights,days,reason) values(?,?,?)",
            (encode(d.weights), d.days, d.reason),
        ).lastrowid
        record(c, "Rules", dict(version=version))
        refresh(c, True)
        return version


class Review(Input):
    reason: Reason
    verified: bool = False
    published: bool = False
    capable: bool = False
    duplicate: bool = False
    distinct: bool = False
    disposition: Literal["Automatic", "Dormant", "Disqualified"] = "Automatic"
    permission: Literal["Unknown", "Consent", "Denied"] = "Unknown"
    preference: Literal["Unknown", "Email", "Phone", "None"] = "Unknown"
    suppressed: bool = False
    permission_reference: str = Field(default="", max_length=300)
    override: Percent | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.permission == "Consent" and (
            not self.permission_reference or self.preference not in ("Email", "Phone")
        ):
            raise ValueError("Consent requires channel and evidence reference")
        return self


@router.post("/review/{bid}")
def review(bid: Key, d: Review):
    with engine.begin() as c:
        start(c)
        b = get(c, bid)
        ensure(
            not d.published or b["contact"],
            "Record the public business contact before confirmation",
        )
        old = last(c, "lead_review", bid)
        ensure(
            not (
                old.get("suppressed")
                or old.get("permission") == "Denied"
                or old.get("preference") == "None"
            )
            or d.suppressed
            or (
                not old.get("suppressed")
                and (d.permission == "Denied" or d.preference == "None")
            )
            or (
                d.permission == "Consent"
                and d.permission_reference != old.get("permission_reference")
            ),
            "Suppression requires fresh documented consent to release",
        )
        c.exec_driver_sql(
            "insert or replace into lead_review(bid,data) values(?,?)",
            (bid, d.model_dump_json()),
        )
        if d.suppressed or d.permission != "Consent" or d.preference == "None":
            from backend.sales import pause

            pause(c, bid)
        record(c, "Review", d.model_dump(), bid)
        return calculate(c, b)


class EditService(Service):
    id: ID | None = None


@router.post("/service")
def service(d: EditService):
    with engine.begin() as c:
        start(c)
        items = catalogue(c)
        sid = d.id or max(items, default=0) + 1
        ensure(not d.id or sid in items, "Service not found")
        ensure(
            not any(
                k != sid and s["name"].casefold() == d.name.casefold()
                for k, s in items.items()
            ),
            "Duplicate service name",
        )
        version = items.get(sid, {}).get("version", 0) + 1
        data = d.model_dump(mode="json", exclude={"id", "name"})
        items[sid] = dict(**data, name=d.name, id=sid, version=version)
        try:
            validate_catalogue(items)
        except ValueError as e:
            raise HTTPException(400, str(e))
        c.exec_driver_sql(
            "insert into service(id,name,version,data) values(?,?,?,?) on conflict(id) do update set name=excluded.name,version=excluded.version,data=excluded.data",
            (sid, d.name, version, encode(data)),
        )
        record(c, "Service", items[sid])
        refresh(c, True)
        return sid


class Decision(Input):
    decision: Literal["Accepted", "Rejected", "Pending"]
    reason: Reason
    scope: str = Field(default="", max_length=1500)
    once: Money | None = None
    monthly: Money | None = None


@router.post("/match/{mid}")
def decide(mid: Key, d: Decision):
    with engine.begin() as c:
        start(c)
        refresh(c)
        item = rows(c, "select * from service_match where id=? and current=1", mid)
        ensure(item, "Match has expired. Refresh the lead.")
        r = item[0]
        amendment = d.model_dump(mode="json", exclude={"decision"})
        if d.decision == r["decision"] and json.loads(r["amendment"]) == amendment:
            return
        c.exec_driver_sql(
            "update service_match set decision=?,amendment=? where id=?",
            (d.decision, encode(amendment), mid),
        )
        record(
            c,
            "Recommendation",
            dict(match=mid, service=r["sid"], **d.model_dump(mode="json")),
            r["bid"],
        )
        calculate(c, get(c, r["bid"]))


class Build(Package):
    save: bool = False


@router.post("/package/{bid}")
def build(bid: Key, d: Build):
    with engine.begin() as c:
        start(c)
        b = get(c, bid)
        items = catalogue(c)
        calculate(c, b, items)
        approvals = {}
        for m in recommendations(c, bid, items):
            if (
                m["decision"] == "Accepted"
                and m["service"] in items
                and m["version"] == items[m["service"]]["version"]
            ):
                approvals[str(m["service"])] = [m["id"], m["amendment"]]
                for k in ["once", "monthly"]:
                    if m["amendment"].get(k) is not None:
                        items[m["service"]][k] = m["amendment"][k]
        try:
            estimate = valuation(d, items)
        except ValueError as e:
            raise HTTPException(400, str(e))
        result = dict(
            input=d.model_dump(mode="json", exclude={"save"}),
            estimate=estimate,
            approvals=approvals,
            services=[items[i] for i in d.selected + d.optional],
        )
        if d.save:
            version = c.exec_driver_sql(
                "select coalesce(max(version),0)+1 from package_version where bid=?",
                (bid,),
            ).scalar()
            c.exec_driver_sql(
                "insert into package_version(bid,version,data) values(?,?,?)",
                (bid, version, encode(result)),
            )
            record(
                c, "Package", dict(version=version, contract=estimate["contract"]), bid
            )
            calculate(c, b)
            result["version"] = version
        return result


class Outcome(Input):
    decision: Literal["Accepted", "Declined"]
    proposal: ID
    reason: Reason
    contract: Money | None = None
    costs: Money | None = None
    purchased: list[ID] = Field(default_factory=list, max_length=40)


@router.post("/outcome/{bid}")
def feedback(bid: Key, d: Outcome):
    with engine.begin() as c:
        start(c)
        b = get(c, bid)
        ensure(
            rows(
                c,
                "select 1 from document where id=? and bid=? and kind='Proposal'",
                d.proposal,
                bid,
            ),
            "Choose an existing proposal",
        )
        ensure(
            not rows(
                c,
                "select 1 from commercial_event where bid=? and kind in ('Accepted','Declined') and json_extract(detail,'$.proposal')=?",
                bid,
                d.proposal,
            ),
            "Outcome already recorded",
        )
        if d.decision == "Accepted":
            ensure(
                d.contract is not None
                and d.purchased
                and len(set(d.purchased)) == len(d.purchased)
                and set(d.purchased) <= catalogue(c).keys(),
                "Enter actual contract amount and distinct purchased services",
            )
        else:
            ensure(
                d.contract is None and d.costs is None and not d.purchased,
                "Declined proposals cannot have purchased services or costs",
            )
        record(c, d.decision, d.model_dump(mode="json"), bid)
        calculate(c, b)


class Filters(Input):
    query: str = Field(default="", max_length=100)
    town: str = ""
    province: str = ""
    municipality: str = ""
    industry: str = ""
    state: str = ""
    service: ID | None = None
    score: Percent | None = None
    confidence: Percent | None = None
    completeness: Percent | None = None
    value: Money | None = None
    recency: Literal["", "Current", "Missing", "Failed", "Expired"] = ""
    customer: Literal["", "Yes", "No"] = ""

    def matches(self, r):
        if self.query.casefold() not in r["name"].casefold():
            return False
        for k in ["town", "province", "municipality", "industry", "state", "recency"]:
            if (
                getattr(self, k)
                and getattr(self, k).casefold() != (r[k] or "").casefold()
            ):
                return False
        for k in ["score", "confidence", "completeness", "value"]:
            v = getattr(self, k)
            if v is not None and (
                r[k] is None or r[k] < (v * 100 if k == "value" else v)
            ):
                return False
        return (not self.customer or r["customer"] == (self.customer == "Yes")) and (
            not self.service or self.service in r["services"]
        )


class Query(Input):
    filters: Filters = Field(default_factory=Filters)
    offset: int = Field(default=0, ge=0)
    save: str = Field(default="", max_length=80)
    export: bool = False


def csv_response(data, name):
    s = io.StringIO()
    csv.writer(s).writerows(data)
    return Response(
        s.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}.csv"},
    )


@router.post("/queue")
def queue(d: Query):
    with engine.begin() as c:
        start(c)
        if d.save:
            c.exec_driver_sql(
                "insert or replace into segment values(?,?)",
                (d.save, d.filters.model_dump_json()),
            )
            record(c, "Saved segment", {})
        selected = [r for r in leads(c) if d.filters.matches(r)]
        if d.export:
            fields = [
                "id",
                "state",
                "score",
                "confidence",
                "coverage",
                "completeness",
                "recency",
                "value",
                "action",
            ]
            record(c, "Segment export", dict(count=len(selected)))
            return csv_response(
                [fields[:-2] + ["estimate_ZAR_cents", "action"]]
                + [[r[k] for k in fields] for r in selected],
                "segment",
            )
        return dict(
            total=len(selected),
            rows=selected[d.offset : d.offset + 50],
            segments={
                r["name"]: json.loads(r["data"])
                for r in rows(c, "select * from segment order by name")
            },
            priority=sum(r["state"] == STATES[4] for r in selected),
            ready=sum(r["state"] == STATES[5] for r in selected),
            pipeline=sum(r["value"] for r in selected if r["eligible_value"]),
        )


@router.get("/config")
def config():
    with engine.connect() as c:
        return dict(
            services=list(catalogue(c).values()),
            states=STATES,
            templates=TEMPLATES,
            codes=list(RULES),
            rules=[
                {**r, "weights": json.loads(r["weights"])}
                for r in rows(c, "select * from scoring_rule order by version desc")
            ],
        )


@router.get("/profile/{bid}")
def profile(bid: Key):
    with engine.begin() as c:
        start(c)
        b = get(c, bid)
        score = calculate(c, b)
        snapshot = last(c, "lead_snapshot", bid)
        review = last(c, "lead_review", bid)
        if snapshot["expired_review"]:
            review.update(verified=False, published=False, capable=False, override=None)
        return dict(
            business=b,
            score=score,
            review=review,
            lead=snapshot,
            matches=recommendations(c, bid, catalogue(c)),
            packages=[
                dict(
                    version=x["version"], created=x["created"], **json.loads(x["data"])
                )
                for x in rows(
                    c,
                    "select * from package_version where bid=? order by version desc",
                    bid,
                )
            ],
            proposals=rows(
                c,
                "select id,created,cents from document where kind='Proposal' and bid=? order by id desc",
                bid,
            ),
            history=[
                dict(**x, details=json.loads(x["detail"]))
                for x in rows(
                    c,
                    "select kind,created,detail from commercial_event where bid=? order by id desc limit 100",
                    bid,
                )
            ],
            scores=[
                dict(created=x["created"], **json.loads(x["detail"]))
                for x in rows(
                    c,
                    "select * from activity where bid=? and kind='Score' order by id desc limit 50",
                    bid,
                )
            ],
        )


@router.get("/brief")
def daily(export: bool = False):
    with engine.begin() as c:
        start(c)
        report = briefing(c)
        if export:
            record(c, "Brief export", dict(day=report["day"]))
            return csv_response(
                [["Day", "Measure", "Count or ZAR cents", "Internal IDs"]]
                + [
                    [report["day"], k, len(v), " ".join(map(str, v))]
                    for k, v in report["groups"].items()
                ]
                + [
                    [
                        report["day"],
                        "Estimated pipeline (ZAR cents)",
                        report["pipeline"],
                        "",
                    ]
                ],
                "brief",
            )
        return dict(
            **report,
            archive=[
                dict(created=x["created"], **json.loads(x["data"]))
                for x in rows(c, "select * from briefing order by id desc limit 30")
            ],
            feedback=rows(
                c,
                "select kind,count(*) total from commercial_event where kind in ('Prepared','Accepted','Declined') group by kind",
            ),
            decisions=rows(
                c,
                "select decision,count(*) total from service_match where current=1 group by decision",
            ),
            contracts=rows(
                c,
                "select json_extract(detail,'$.contract') amount,json_extract(detail,'$.costs') costs from commercial_event where kind='Accepted'",
            ),
        )


class Schedule(Input):
    kind: Literal["Briefing", "Lead refresh"]
    due: datetime
    daily: bool = False
    request: str = Field(min_length=8, max_length=100)


@router.post("/schedule")
def schedule(d: Schedule):
    ensure(not d.due.tzinfo and 2000 <= d.due.year <= 2100, "Use Johannesburg time")
    due = int(d.due.replace(tzinfo=ZoneInfo("Africa/Johannesburg")).timestamp())
    with engine.begin() as c:
        start(c)
        existing = rows(c, "select * from job where request=?", d.request)
        if existing:
            ensure(
                existing[0]["kind"] == d.kind
                and existing[0]["due"] == due
                and existing[0]["repeat_daily"] == d.daily,
                "Request key in use",
            )
            return existing[0]["id"]
        ensure(
            not rows(
                c,
                "select id from job where kind=? and state in ('PENDING','RUNNING') and (due=? or (repeat_daily=1 and ?=1))",
                d.kind,
                due,
                d.daily,
            ),
            "Already scheduled",
        )
        return c.exec_driver_sql(
            "insert into job(kind,note,due,request,repeat_daily) values(?,?,?,?,?)",
            (d.kind, "Daily" if d.daily else "One time", due, d.request, d.daily),
        ).lastrowid


@router.post("/ack/{bid}")
def ack(bid: Key):
    with engine.begin() as c:
        ensure(
            c.exec_driver_sql(
                "update job set acknowledged=1 where id=? and kind='Reminder' and state='COMPLETED'",
                (bid,),
            ).rowcount,
            "Complete reminder first",
        )
