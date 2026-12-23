"""Shared validation and write path for manual, file and permitted feed records."""

from collections import Counter
from backend.db import log, rows
from connectors.files import parse, valid_url
from intelligence.score import calculate

PROVINCES = [
    "Eastern Cape",
    "Free State",
    "Gauteng",
    "KwaZulu-Natal",
    "Limpopo",
    "Mpumalanga",
    "North West",
    "Northern Cape",
    "Western Cape",
]
TOWNS = {
    "Acornhoek": "Bushbuckridge",
    "Bushbuckridge": "Bushbuckridge",
    "Thulamahashe": "Bushbuckridge",
    "Hoedspruit": "Maruleng",
    "Hazyview": "City of Mbombela",
    "Mbombela": "City of Mbombela",
    "Graskop": "Thaba Chweu",
}
CATEGORIES = [
    "Hardware stores",
    "Automotive businesses",
    "Restaurants",
    "Retail stores",
    "Salons and barbershops",
    "Construction companies",
    "Guesthouses",
    "Accommodation businesses",
    "Professional services",
    "Independent local businesses",
]
FIELDS = "name location industry contact url source town municipality province".split()


def normalise(r):
    def canonical(s, options):
        return next((x for x in options if s.casefold() == x.casefold()), s)

    town = canonical(r["town"] or r["location"].split(",")[0].strip(), TOWNS)
    if town in TOWNS:
        r["town"] = town
        r["municipality"] = r["municipality"] or TOWNS[town]
        r["province"] = r["province"] or (
            "Limpopo" if town == "Hoedspruit" else "Mpumalanga"
        )
    r["province"] = canonical(r["province"], PROVINCES)
    r["industry"] = canonical(r["industry"], CATEGORIES)
    if not r["identity"].split("|")[0]:
        return "Business name required"
    if not valid_url(r["url"]):
        return "Invalid website"
    if max(len(r[k]) for k in FIELDS) > 300:
        return "Field exceeds 300 characters"
    if any(any(ord(c) < 32 for c in r[k]) for k in FIELDS):
        return "Invalid control character"
    return ""


def record_source(c, bid, source):
    c.exec_driver_sql("insert into attribution(bid,source) values(?,?)", (bid, source))


def ingest(c, text, save=False, merge=False, origin="Local", job=None):
    records = parse(text)
    seen = {}
    counts = Counter()
    for r in records:
        if job and r["source"] == "Local import":
            r["source"] = origin
        error = normalise(r)
        key = r.pop("identity")
        if error:
            r.update(result="Invalid", error=error)
            counts["Invalid"] += 1
            continue
        existing = rows(c, "select * from business where identity=?", key)
        if key in seen or existing:
            r["result"] = "Duplicate"
            if existing or key in seen:
                b = existing[0] if existing else seen[key]
                r["match"] = b.get("id", "earlier row")
                additions = {
                    k: r[k]
                    for k in [
                        "industry",
                        "contact",
                        "url",
                        "town",
                        "municipality",
                        "province",
                    ]
                    if not b[k] and r[k]
                }
                r["additions"] = additions
                if save and merge:
                    bid = b["id"]
                    if additions:
                        c.exec_driver_sql(
                            "update business set "
                            + ",".join(k + "=?" for k in additions)
                            + " where id=?",
                            (*additions.values(), bid),
                        )
                    record_source(c, bid, r["source"])
                    log(
                        c,
                        bid,
                        "Merge",
                        "Added source and filled empty fields: " + ", ".join(additions),
                    )
                    calculate(c, {**b, **additions})
                    r["result"] = "Merged"
        else:
            r["result"] = "Ready"
            if save:
                bid = c.exec_driver_sql(
                    "insert into business("
                    + ",".join(FIELDS)
                    + ",identity) values(?,?,?,?,?,?,?,?,?,?)",
                    (*(r[k] for k in FIELDS), key),
                ).lastrowid
                log(c, bid, "Stage", "Discovered")
                record_source(c, bid, r["source"])
                if job and origin != r["source"]:
                    record_source(c, bid, origin)
                r["result"] = "Saved"
        seen.setdefault(key, r)
        counts[r["result"]] += 1
    if save:
        c.exec_driver_sql(
            "insert into discovery(origin,saved,duplicates,invalid,merged,job_id) values(?,?,?,?,?,?)",
            (
                origin,
                counts["Saved"],
                counts["Duplicate"],
                counts["Invalid"],
                counts["Merged"],
                job,
            ),
        )
    return records
