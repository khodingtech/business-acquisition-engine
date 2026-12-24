"""Qualification gates are independent of the numeric priority score."""

import json

from backend.db import rows
from intelligence.commercial import record
from intelligence.rules import RULES

STATES = [
    "Unqualified",
    "Research required",
    "Insufficient evidence",
    "Qualified",
    "High-priority opportunity",
    "Ready for proposal review",
    "Dormant",
    "Disqualified",
]
QUALIFIED = STATES[3:6]


def match(c, b, audit_id, items):
    bid = b["id"]
    evidence = {}
    if audit_id:
        for row in rows(
            c, "select id,code,data from observation where audit=?", audit_id
        ):
            f = json.loads(row["data"])
            if (
                f["state"] == "Verified"
                and f["passed"] is False
                and row["code"] in RULES
            ):
                evidence[row["code"]] = dict(
                    id=row["id"],
                    title=f["title"],
                    source=f["source"],
                    observed=f["observed"],
                    confidence=f["confidence"],
                    code=f["code"],
                )
    c.exec_driver_sql(
        "update service_match set current=0 where bid=? and current=1", (bid,)
    )
    for sid, s in items.items():
        hits = [evidence[k] for k in s["codes"] if k in evidence]
        if not s["active"] or not hits:
            continue
        c.exec_driver_sql(
            """insert into service_match(bid,sid,audit,version,evidence) values(?,?,?,?,?)
  on conflict(bid,sid,audit,version) do update set current=1""",
            (bid, sid, audit_id, s["version"], json.dumps(hits)),
        )
    return recommendations(c, bid, items)


def recommendations(c, bid, items):
    result = []
    for m in rows(
        c, "select * from service_match where current=1 and bid=? order by sid", bid
    ):
        s = items[m["sid"]]
        hits = json.loads(m["evidence"])
        edits = json.loads(m["amendment"])
        result.append(
            dict(
                id=m["id"],
                bid=bid,
                service=s["id"],
                name=s["name"],
                audit=m["audit"],
                version=m["version"],
                decision=m["decision"],
                evidence=hits,
                reason=" · ".join(dict.fromkeys(RULES[h["code"]][1] for h in hits)),
                confidence=min(h["confidence"] for h in hits),
                priority="High"
                if any(h["code"] in ("links", "images", "overflow") for h in hits)
                else "Medium",
                once=s["once"],
                monthly=s["monthly"],
                deliverables=s["deliverables"]
                or " · ".join(RULES[h["code"]][2] for h in hits),
                effort=s["hours"] or " + ".join(RULES[h["code"]][3] for h in hits),
                skills=s["skills"],
                prerequisites=[items[i]["name"] for i in s["dependencies"]],
                **{"amendment": edits},
            )
        )
    return result


def qualify(b, review, score, matches, stale, duplicate, has_package, outcome):
    customer = b["stage"] in ("Active client", "Closed won") or outcome == "Accepted"
    state = "Unqualified"
    reasons = []
    action = "Request human review"
    restricted = (
        review.get("suppressed")
        or review.get("preference") == "None"
        or review.get("permission") == "Denied"
    )
    contact = bool(b["contact"] and review.get("published"))
    permitted = bool(
        not restricted
        and review.get("permission") == "Consent"
        and review.get("preference") in ("Email", "Phone")
        and contact
    )
    viable = [m for m in matches if m["decision"] != "Rejected"]
    accepted = [m for m in viable if m["decision"] == "Accepted"]
    if review.get("disposition") == "Disqualified" or b["stage"] == "Disqualified":
        state = "Disqualified"
        reasons.append("Explicit operator decision")
    elif review.get("disposition") == "Dormant" or b["stage"] == "Dormant":
        state = "Dormant"
        reasons.append("Dormant by operator decision")
    elif customer:
        reasons.append("Existing customer. Excluded from acquisition")
        action = "Review existing opportunity"
    elif b["stage"] == "Closed lost" or outcome == "Declined":
        reasons.append("Closed or declined opportunity")
        action = "Mark dormant"
    elif duplicate:
        state = "Research required"
        reasons.append("Potential duplicate website or operator flag")
    elif restricted:
        state = "Research required"
        reasons.append("Contact restriction in effect")
        action = "Review communication permissions"
    elif not review.get("verified"):
        state = "Insufficient evidence"
        reasons.append("Identity needs dated verification")
        action = "Verify business information"
    elif not b["url"]:
        state = "Insufficient evidence"
        reasons.append("No registered website. Absence is not confirmed")
        action = "Add missing evidence"
    elif stale:
        state = "Research required"
        reasons.append("Website evidence expired")
        action = "Repeat outdated audit"
    elif score["weights_and_values"]["Digital"][1] is None:
        state = "Insufficient evidence"
        reasons.append("No usable website evidence")
        action = "Run website audit"
    elif not viable:
        reasons.append("No current actionable service match")
        action = "Review service recommendations" if matches else "Add missing evidence"
    elif not contact:
        state = "Research required"
        reasons.append("Public channel not confirmed")
        action = "Confirm business contact channel"
    elif not permitted:
        state = "Research required"
        reasons.append("Document channel-specific permission before outreach")
        action = "Review communication permissions"
    elif not review.get("capable"):
        state = "Research required"
        reasons.append("Confirm skills and prerequisites")
        action = "Review service recommendations"
    elif any(
        score["weights_and_values"][k][1] is None
        for k in ("Suitability", "Geographic", "Commercial")
    ):
        state = "Insufficient evidence"
        reasons.append("Complete the suitability, commercial and geographic assessment")
        action = "Add missing evidence"
    elif (
        min(score["weights_and_values"][k][1] for k in ("Suitability", "Geographic"))
        < 40
    ):
        reasons.append("Geography or suitability below the 40 point minimum")
    elif score["coverage"] < 75 or score["confidence"] < 70 or score["score"] is None:
        state = "Insufficient evidence"
        reasons.append("Coverage below 75 or confidence below 70")
        action = "Add missing evidence"
    elif score["score"] < 50:
        reasons.append("Below the 50 point qualification threshold")
    else:
        state = (
            "High-priority opportunity"
            if score["score"] >= 75
            and score["base"] >= 75
            and score["coverage"] >= 90
            and score["confidence"] >= 75
            else "Qualified"
        )
        reasons.append(
            "Evidence, capability, territory and communication checks passed"
        )
        action = "Review service recommendations"
        if accepted and has_package:
            state = "Ready for proposal review"
            action = "Prepare proposal"
            reasons.append("Accepted service and current package")
        if outcome == "Prepared":
            action = (
                "Prepare call script"
                if review["preference"] == "Phone"
                else "Prepare outreach draft"
            )
        if b["stage"] == "Contacted":
            action = "Schedule follow-up"
        if b["stage"] in ("Negotiating", "Responded"):
            action = "Review existing opportunity"
    if score.get("override") is not None:
        reasons.append("Manual score override recorded")
    return dict(
        state=state,
        reasons=reasons,
        action=action,
        customer=customer,
        permitted=permitted,
        restricted=bool(restricted),
    )


def transition(c, b, result):
    prev = c.exec_driver_sql(
        "select data from lead_snapshot where bid=?", (b["id"],)
    ).scalar()
    if prev and json.loads(prev) == result:
        return
    before = json.loads(prev)["state"] if prev else None
    c.exec_driver_sql(
        """insert into lead_snapshot(bid,data,checked) values(?,?,date('now'))
 on conflict(bid) do update set data=excluded.data,changed=current_timestamp,checked=excluded.checked""",
        (b["id"], json.dumps(result)),
    )
    record(c, "Qualification", dict(previous=before, **result), b["id"])
