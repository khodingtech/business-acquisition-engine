import json

from backend.db import log, rows
from intelligence.commercial import catalogue, last
from intelligence.qualification import match, qualify, transition


def rule(c):
    r = rows(c, "select * from scoring_rule order by version desc limit 1")[0]
    r["weights"] = json.loads(r["weights"])
    return r


def calculate(c, b, items=None, config=None):
    bid = b["id"]
    cfg = config or rule(c)
    items = items or catalogue(c)
    cutoff = c.exec_driver_sql(
        "select datetime('now',?)", (f"-{cfg['days']} days",)
    ).scalar()

    def latest(kind):
        data = rows(
            c,
            "select created,detail from activity where bid=? and kind=? order by id desc limit 1",
            bid,
            kind,
        )
        return (
            (json.loads(data[0]["detail"]), data[0]["created"]) if data else ({}, None)
        )

    web, when = latest("Website")
    manual, assessed = latest("Assessment")
    review = last(c, "lead_review", bid)
    if c.exec_driver_sql("select bid from suppression where bid=?", (bid,)).scalar():
        review = {**review, "suppressed": True}
    checked = c.exec_driver_sql(
        "select created from lead_review where bid=?", (bid,)
    ).scalar()
    expired_review = bool(checked and checked < cutoff)
    expired_assessment = bool(assessed and assessed < cutoff)
    if expired_review:
        review = {**review, "verified": False, "published": False, "capable": False}
    if expired_assessment:
        manual = {}
    stale = bool(when and when < cutoff)
    if stale or web.get("error"):
        web = {}
    audit_id = web.get("audit_id")
    reasons = {}
    if web.get("title") is False or web.get("description") is False:
        reasons["Search engine optimisation"] = (
            "Missing title or description in page HTML"
        )
    if web.get("viewport") is False:
        reasons["Website development"] = "No viewport tag detected"
    if web.get("missing_alt"):
        reasons["Website maintenance"] = "Image elements without alt attributes"
    matches = match(c, b, audit_id, items)
    if audit_id:
        reasons = {
            m["name"]: m["reason"] for m in matches if m["decision"] != "Rejected"
        }
    values = {
        "Digital": min(100, 50 * len(reasons)) if "title" in web else None,
        "Suitability": manual.get("fit"),
        "Commercial": manual.get("potential"),
        "Contact": 100 if b["contact"] else None,
        "Geographic": manual.get("region"),
    }
    grades = {
        "Digital": 100 if audit_id else 60,
        "Contact": 100 if review.get("published") else 30,
        "Suitability": 70,
        "Commercial": 60,
        "Geographic": 80,
    }
    parts = {k: (w, values[k]) for k, w in cfg["weights"].items()}
    covered = sum(w for w, v in parts.values() if v is not None)
    known = [k for k, v in values.items() if v is not None]
    confidence = round(sum(grades[k] for k in known) / len(known)) if known else 0
    base = (
        round(sum(w * v for w, v in parts.values() if v is not None) / covered)
        if covered
        else None
    )
    override = review.get("override") if checked and checked >= cutoff else None
    result = dict(
        score=base if override is None else override,
        base=base,
        override=override,
        coverage=covered,
        confidence=confidence,
        grades={k: grades[k] if k in known else None for k in values},
        weights_and_values=parts,
        services=reasons,
        assessment=manual,
        source=web.get("source"),
        version=cfg["version"],
        assessed=assessed,
        observed=when,
    )
    previous, _ = latest("Score")
    if previous != json.loads(json.dumps(result)):
        log(c, bid, "Score", json.dumps(result))
    duplicate = bool(
        review.get("duplicate")
        or (
            b["url"]
            and not review.get("distinct")
            and c.exec_driver_sql(
                "select 1 from business where id!=? and lower(rtrim(url,'/'))=lower(rtrim(?,'/')) limit 1",
                (bid, b["url"]),
            ).scalar()
        )
    )
    package = last(c, "package_version", bid)
    outcome = c.exec_driver_sql(
        "select kind from commercial_event where bid=? and kind in ('Prepared','Accepted','Declined') order by id desc limit 1",
        (bid,),
    ).scalar()
    if c.exec_driver_sql(
        "select id from commercial_event where bid=? and kind='Accepted'", (bid,)
    ).scalar():
        outcome = "Accepted"
    current = bool(
        package
        and all(
            s["id"] in items and items[s["id"]]["version"] == s["version"]
            for s in package["services"]
        )
    )
    selected = package.get("input", {}).get("selected", [])
    approved = {
        m["service"]
        for m in matches
        if m["decision"] == "Accepted"
        and package.get("approvals", {}).get(str(m["service"]))
        == [m["id"], m["amendment"]]
    }
    allowed = approved.intersection(selected)
    pending = list(allowed)
    while pending:
        for dep in items[pending.pop()]["dependencies"]:
            if dep not in allowed:
                allowed.add(dep)
                pending.append(dep)
    supported = (
        current
        and set(selected) <= allowed
        and not any(
            m["decision"] == "Rejected" and m["service"] in selected for m in matches
        )
    )
    qualification = qualify(
        b, review, result, matches, stale, duplicate, supported, outcome
    )
    snapshot = dict(
        **qualification,
        score=result["score"],
        base=base,
        confidence=confidence,
        coverage=covered,
        version=cfg["version"],
        stale=stale,
        expired_review=expired_review,
        expired_assessment=expired_assessment,
        failed=bool(when and not stale and "title" not in web),
        observed=when,
        completeness=round(
            100
            * sum(
                [
                    bool(review.get("verified")),
                    bool(review.get("published")),
                    bool(review.get("capable")),
                    bool(audit_id),
                    bool(
                        assessed
                        and all(
                            manual.get(k) is not None
                            for k in ("fit", "potential", "region")
                        )
                    ),
                ]
            )
            / 5
        ),
        services=[m["service"] for m in matches if m["decision"] != "Rejected"],
        value=package["estimate"]["contract"] if current else None,
        eligible_value=bool(
            supported and qualification["state"] == "Ready for proposal review"
        ),
        package_current=current,
        override=override,
        duplicate=duplicate,
    )
    transition(c, b, snapshot)
    c.exec_driver_sql(
        "update lead_snapshot set checked=datetime('now') where bid=?", (bid,)
    )
    c.exec_driver_sql("delete from lead_dirty where bid=?", (bid,))
    return result


def refresh(c, force=False):
    cfg = rule(c)
    items = catalogue(c)
    query = "select b.* from business b left join lead_snapshot s on b.id=s.bid left join lead_dirty d on b.id=d.bid"
    if not force:
        query += " where d.bid is not null or s.checked is null or s.checked<datetime('now','-60 seconds')"
    for b in rows(c, query):
        calculate(c, b, items, cfg)
