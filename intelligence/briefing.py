import json

from backend.db import rows
from intelligence.qualification import QUALIFIED, STATES
from intelligence.score import refresh


def leads(c):
    refresh(c)
    results = []
    for r in rows(
        c,
        "select b.id,b.name,b.industry,b.province,b.municipality,b.town,b.created,s.data from business b join lead_snapshot s on s.bid=b.id",
    ):
        r.update(json.loads(r.pop("data")))
        r["recency"] = (
            "Missing"
            if not r["observed"]
            else "Expired"
            if r["stale"]
            else "Failed"
            if r["failed"]
            else "Current"
        )
        results.append(r)
    order = {
        k: i
        for i, k in enumerate(
            [
                STATES[5],
                STATES[4],
                STATES[3],
                STATES[1],
                STATES[2],
                STATES[0],
                STATES[6],
                STATES[7],
            ]
        )
    }
    return sorted(
        results,
        key=lambda r: (
            order[r["state"]],
            -(r["score"] or 0),
            -r["confidence"],
            r["id"],
        ),
    )


def briefing(c):
    queue = leads(c)
    day = c.exec_driver_sql("select date('now','+2 hours')").scalar()

    def ids(predicate):
        return [r["id"] for r in queue if predicate(r)]

    events = rows(
        c,
        "select bid,detail from commercial_event where kind='Qualification' and date(created,'+2 hours')=?",
        day,
    )
    new = {
        e["bid"]
        for e in events
        if (d := json.loads(e["detail"]))["state"] in QUALIFIED
        and d["previous"] not in QUALIFIED
    }
    groups = {
        "New businesses": [
            r["id"]
            for r in rows(
                c, "select id from business where date(created,'+2 hours')=?", day
            )
        ],
        "Newly qualified": ids(lambda r: r["id"] in new and r["state"] in QUALIFIED),
        "High priority": ids(lambda r: r["state"] == STATES[4]),
        "Research needed": ids(lambda r: r["state"] in STATES[1:3]),
        "Proposal review": ids(lambda r: r["state"] == STATES[5]),
        "New recommendations": [
            r["id"]
            for r in rows(
                c,
                "select id from service_match where current=1 and date(created,'+2 hours')=?",
                day,
            )
        ],
        "Outstanding reminders": [
            r["id"]
            for r in rows(
                c,
                "select id from job where kind='Reminder' and due<=unixepoch() and acknowledged=0 and state in ('PENDING','RUNNING','COMPLETED')",
            )
        ],
        "Expired audits": ids(lambda r: r["stale"]),
        "Expired reviews or assessments": ids(
            lambda r: r["expired_review"] or r["expired_assessment"]
        ),
        "Failed jobs": [
            r["id"]
            for r in rows(
                c,
                "select id from job where state='FAILED' and date(updated,'unixepoch','+2 hours')=?",
                day,
            )
        ],
    }
    eligible = [r for r in queue if r["state"] in QUALIFIED and r["eligible_value"]]
    pipeline = sum(r["value"] for r in eligible)
    return dict(day=day, groups=groups, pipeline=pipeline, valued=len(eligible))


def run_job(c, j):
    if j["kind"] == "Lead refresh":
        refresh(c, True)
    if j["kind"] == "Briefing":
        from backend.sales import briefing as team_brief, metrics

        snapshot = briefing(c)
        snapshot["team"] = team_brief(c, 0)
        snapshot["employees"] = {
            e["id"]: team_brief(c, e["id"])
            for e in rows(c, "select id from employee where status='Active'")
        }
        snapshot["performance"] = metrics(c, "2000-01-01", snapshot["day"])
        c.exec_driver_sql(
            "insert or ignore into briefing(job,data) values(?,?)",
            (j["id"], json.dumps(snapshot)),
        )
    if j["repeat_daily"]:
        now = c.exec_driver_sql("select unixepoch()").scalar()
        due = j["due"] + max(1, (now - j["due"]) // 86400 + 1) * 86400
        c.exec_driver_sql(
            "insert or ignore into job(kind,note,due,request,repeat_daily) values(?,?,?,?,1)",
            (j["kind"], j["note"], due, f"daily-{j['kind']}-{due}"),
        )
