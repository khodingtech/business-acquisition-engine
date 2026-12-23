import json
from backend.db import rows, log


def calculate(c, b):
    history = rows(
        c,
        "select * from activity where bid=? and kind in ('Assessment','Website') order by id desc",
        b["id"],
    )

    def latest(kind):
        return next((json.loads(x["detail"]) for x in history if x["kind"] == kind), {})

    web = latest("Website")
    manual = latest("Assessment")
    reasons = {}
    if web.get("title") is False or web.get("description") is False:
        reasons["Search engine optimisation"] = (
            "Missing title or description in page HTML"
        )
    if web.get("viewport") is False:
        reasons["Website development"] = "No viewport tag detected"
    if web.get("missing_alt"):
        reasons["Website maintenance"] = "Image elements without alt attributes"
    parts = {
        "Digital": (30, min(100, 50 * len(reasons)) if "title" in web else None),
        "Suitability": (25, manual.get("fit")),
        "Commercial": (20, manual.get("potential")),
        "Contact": (15, 100 if b["contact"] else None),
        "Geographic": (10, manual.get("region")),
    }
    weight = sum(w for w, v in parts.values() if v is not None)
    result = dict(
        score=round(sum(w * v for w, v in parts.values() if v is not None) / weight)
        if weight
        else None,
        coverage=weight,
        weights_and_values=parts,
        services=reasons,
        assessment=manual,
        source=web.get("source"),
    )
    log(c, b["id"], "Score", json.dumps(result))
    return result
