"""Catalogue constraints and reproducible, decimal-safe fee snapshots."""

import json
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.db import rows
from intelligence.rules import RULES

ID = Annotated[int, Field(gt=0, lt=2**63)]
Money = Annotated[Decimal, Field(ge=0, max_digits=11, decimal_places=2)]
Reason = Annotated[str, Field(min_length=1, max_length=800)]
Percent = Annotated[int, Field(ge=0, le=100, strict=True)]
TEMPLATES = {
    "Starter": "750.00",
    "Growth": "1500.00",
    "Professional": "3000.00",
    "Custom": None,
}


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Service(Input):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    deliverables: str = Field(default="", max_length=1500)
    model: Literal["Once-off", "Monthly", "Both", "Custom"] = "Custom"
    once: Money | None = None
    monthly: Money | None = None
    hours: Money | None = None
    monthly_hours: Money | None = None
    cost: Money | None = None
    monthly_cost: Money | None = None
    skills: str = Field(default="", max_length=500)
    dependencies: list[ID] = Field(default_factory=list, max_length=30)
    codes: list[str] = Field(default_factory=list, max_length=20)
    active: bool = True

    @model_validator(mode="after")
    def valid(self):
        if set(self.codes) - RULES.keys() or len(set(self.codes)) != len(self.codes):
            raise ValueError("Invalid evidence rule")
        if len(set(self.dependencies)) != len(self.dependencies):
            raise ValueError("Duplicate prerequisite")
        if (
            self.model == "Monthly"
            and self.once
            or self.model == "Once-off"
            and self.monthly
        ):
            raise ValueError("Pricing model conflict")
        return self


def catalogue(c):
    return {
        r["id"]: dict(
            id=r["id"],
            version=r["version"],
            **Service.model_validate(
                dict(**json.loads(r["data"]), name=r["name"])
            ).model_dump(mode="json"),
        )
        for r in rows(c, "select * from service order by id")
    }


def validate_catalogue(items):
    claimed = set()
    visited = set()
    for sid, s in items.items():
        if not s["active"]:
            continue
        if claimed.intersection(s["codes"]):
            raise ValueError(
                "One active service per evidence rule. Release overlapping codes first."
            )
        claimed.update(s["codes"])

        def visit(key, path):
            if key in visited:
                return
            if key in path or key not in items or not items[key]["active"]:
                raise ValueError("Missing, inactive or circular prerequisite")
            for dep in items[key]["dependencies"]:
                visit(dep, path | {key})
            visited.add(key)

        visit(sid, set())


class Package(Input):
    name: str = Field(min_length=1, max_length=100)
    selected: list[ID] = Field(min_length=1, max_length=40)
    optional: list[ID] = Field(default_factory=list, max_length=40)
    once: Money | None = None
    monthly: Money | None = None
    discount: Decimal = Field(default=Decimal(0), ge=0, le=100, decimal_places=2)
    months: int = Field(default=12, ge=1, le=120)
    third_party: Money = Decimal(0)
    advertising: Money = Decimal(0)
    scope: str = Field(default="", max_length=2500)


def cents(x):
    return int((Decimal(x) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def valuation(p, items):
    all_ids = p.selected + p.optional
    if len(set(all_ids)) != len(all_ids):
        raise ValueError("Duplicate or overlapping optional services")
    if any(i not in items or not items[i]["active"] for i in all_ids):
        raise ValueError("Choose active services")
    services = [items[i] for i in p.selected]
    if any(set(s["dependencies"]) - set(p.selected) for s in services):
        raise ValueError("Include required prerequisites exactly once")

    def total(key):
        if any(s[key] is None for s in services):
            return None
        return sum((Decimal(s[key]) for s in services), Decimal(0))

    def fee(key):
        amount = getattr(p, key)
        if amount is None:
            amount = total(key)
        if amount is None:
            raise ValueError(
                "Set both package fee totals or price every selected service. Enter zero explicitly if appropriate."
            )
        return cents(amount * (100 - p.discount) / 100)

    once, monthly = fee("once"), fee("monthly")
    value = once + monthly * p.months
    setup, ongoing = total("cost"), total("monthly_cost")
    cost = (
        None if setup is None or ongoing is None else cents(setup + ongoing * p.months)
    )
    profit = value - cost if cost is not None else None
    margin = (
        str(
            (Decimal(profit) * 100 / value).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )
        if profit is not None and value
        else None
    )
    initial, later = total("hours"), total("monthly_hours")
    return dict(
        once=once,
        monthly=monthly,
        annual=once + monthly * min(12, p.months),
        contract=value,
        third_party=cents(p.third_party),
        advertising=cents(p.advertising),
        setup_cost=None if setup is None else cents(setup),
        monthly_cost=None if ongoing is None else cents(ongoing),
        cost=cost,
        profit=profit,
        margin=margin,
        hours=str(initial + later * p.months)
        if initial is not None and later is not None
        else None,
        setup_hours=None if initial is None else str(initial),
        monthly_hours=None if later is None else str(later),
    )


def record(c, kind, data, bid=None):
    c.exec_driver_sql(
        "insert into commercial_event(bid,kind,detail) values(?,?,?)",
        (bid, kind, json.dumps(data)),
    )


def last(c, table, bid):
    # Callers supply only internal table names.
    r = rows(c, f"select * from {table} where bid=? order by rowid desc limit 1", bid)
    return json.loads(r[0]["data"]) if r else {}


def draft_restricted(review):
    return bool(
        review.get("suppressed")
        or review.get("permission") == "Denied"
        or review.get("preference") in ("None", "Phone")
    )
