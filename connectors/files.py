import csv, io, json, re


def parse(text):
    text = text.lstrip("\ufeff \r\n\t")
    try:
        items = (
            json.loads(text)
            if text.startswith("[")
            else list(csv.DictReader(io.StringIO(text), strict=True))
        )
    except csv.Error as exc:
        raise ValueError from exc
    if not items or len(items) > 500:
        raise ValueError
    for item in items:
        if (
            not isinstance(item, dict)
            or "name" not in item
            or None in item
            or any(not isinstance(v, str) for v in item.values())
        ):
            raise ValueError
        r = {
            k: " ".join(item.get(k, "").split())
            for k in "name location industry contact url source".split()
        }
        r["source"] = r["source"] or "Local import"
        r["identity"] = "|".join(
            re.sub(r"\W", "", r[k].casefold()) for k in ("name", "location")
        )
        item.clear()
        item.update(r)
    return items


def valid_url(value):
    import httpx

    if not value:
        return True
    try:
        u = httpx.URL(value)
        return bool(
            u.host
            and u.scheme in ("http", "https")
            and not (u.userinfo or u.query or u.fragment or u.port or "\\" in value)
        )
    except httpx.InvalidURL:
        return False
