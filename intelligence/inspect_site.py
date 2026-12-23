"""Collect bounded public-page evidence. Do not retain response bodies or contact values."""

import json
import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from intelligence import mobile
from intelligence.policy import Reader, safe_url
from intelligence.rules import GROUPS, RULES, Settings

NETWORK = (ValueError, OSError, httpx.HTTPError, httpx.InvalidURL)
FAIL = "Check failed"
NA = "Not applicable"
UNKNOWN = "Unknown"


def inspect(url, config=None, browser=False, progress=lambda n: None):
    config = config or Settings()
    findings = []
    summary = dict(source=url, confidence="Unknown")

    def emit(
        code,
        title,
        value,
        source=None,
        *,
        state="Verified",
        detail="",
        expected=None,
        passed=None,
        method="HTTP",
        excerpt="",
    ):
        rule = RULES.get(code)
        issue = state == "Verified" and passed is False and rule
        category = next(
            (g for g, keys in GROUPS.items() if code in keys),
            "Public presence" if method == "HTML" else "Website",
        )
        findings.append(
            dict(
                code=code,
                category=category,
                title=title,
                description=detail or title,
                source=source or url,
                observed=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                value=value,
                expected=expected,
                excerpt=(
                    excerpt or f"{title}: {value if value is not None else state}"
                )[:300],
                confidence={"Verified": 100, "Estimated": 60}.get(state, 0),
                severity=("High" if code in ("links", "images") else "Medium")
                if issue
                else "Information",
                state=state,
                action=rule[2]
                if issue
                else "Review manually"
                if state in (UNKNOWN, FAIL)
                else "No automatic action",
                method=method,
                passed=passed,
            )
        )

    def finish():
        summary["findings"] = findings
        return summary

    emit(
        "registered",
        "Website registered",
        True,
        method="Business record",
        detail="Operator-provided URL, ownership not verified",
    )
    try:
        reader = Reader(url, config.delay, progress, emit)
        page = reader.get(url)
    except NETWORK as exc:
        summary["error"] = "Check failed or URL blocked"
        summary["retryable"] = isinstance(exc, (httpx.TimeoutException, TimeoutError))
        emit(
            "available",
            "Page response",
            None,
            state=FAIL,
            detail="Request blocked or unavailable. No absence inferred.",
        )
        emit(
            "tls",
            "TLS verification",
            None,
            state=FAIL
            if isinstance(exc, httpx.ConnectError)
            and "CERTIFICATE_VERIFY_FAILED" in str(exc)
            else UNKNOWN,
            detail="No successful verified TLS session for this page",
        )
        return finish()
    src = page["source"]
    status = page["status"]
    summary.update(
        source=src,
        status=status,
        https=page["https"],
        redirect=any(f["code"] == "redirect" for f in findings),
        confidence="Verified HTTP response",
    )
    emit("status", "HTTP response status", status, src)
    emit(
        "available",
        "Page returned successfully",
        status,
        src,
        state="Verified" if status == 200 else UNKNOWN,
        passed=True if status == 200 else None,
        expected=200,
    )
    emit(
        "https",
        "HTTPS observed",
        page["https"] or None,
        src,
        state="Verified" if page["https"] else UNKNOWN,
        detail="Only the registered address and permitted redirect chain were checked",
    )
    emit(
        "tls",
        "TLS chain and hostname",
        "Accepted by HTTPX" if page["https"] else None,
        src,
        state="Verified" if page["https"] else NA,
        detail="Default certificate trust and date checks during handshake. No revocation assessment.",
    )
    if status != 200 or page["type"] != "text/html":
        emit(
            "html",
            "HTML inspection",
            None,
            src,
            state=FAIL,
            detail="No usable 200 HTML response",
        )
        return finish()
    body = page["body"]
    soup = BeautifulSoup(body, "html.parser")
    if (
        not body.strip()
        or not soup.find()
        or soup.select_one("input[type=password]")
        or (
            soup.title
            and re.search(
                r"captcha|access denied|just a moment|verify you are human",
                soup.title.get_text(),
                re.I,
            )
        )
    ):
        emit(
            "html",
            "Unusable or restricted page",
            None,
            src,
            state=FAIL,
            detail="No further inspection or requests.",
        )
        return finish()
    summary["load_ms"] = page["load_ms"]
    emit(
        "latency",
        "Response time (ms)",
        page["load_ms"],
        src,
        detail="One HTTP transfer including connection and body, excluding DNS and rendering",
    )
    emit("bytes", "HTML bytes", len(body), src)

    def html(k, title, v, expected=True, state="Verified", excerpt=""):
        emit(
            k,
            title,
            v,
            src,
            passed=(v == expected if expected is not None else None),
            expected=expected,
            state=state,
            method="HTML",
            excerpt=excerpt,
            detail="Observed in the sampled HTML only",
        )

    def has(k, title, present, excerpt=""):
        html(
            k,
            title,
            True if present else None,
            state=(
                "Estimated"
                if k in ("booking", "enquiry", "commerce", "catalogue", "contact_page")
                else "Verified"
            )
            if present
            else UNKNOWN,
            excerpt=excerpt,
        )

    def meta(name):
        return any(
            t.get("name", "").lower() == name and t.get("content", "").strip()
            for t in soup.find_all("meta")
        )

    title = bool(soup.title and soup.title.get_text(strip=True))
    description = bool(meta("description"))
    viewport = bool(meta("viewport"))
    alt = len(soup.select("img:not([alt])"))
    summary.update(
        title=title, description=description, viewport=viewport, missing_alt=alt
    )
    html("title", "Nonempty title", title)
    html("description", "Meta description with content", description)
    html("viewport", "Viewport declared", viewport)
    html("alt", "Images without alt attribute", alt, 0, "Verified" if soup.img else NA)
    html(
        "language",
        "Document language declared",
        bool(soup.html and soup.html.get("lang", "").strip()),
    )
    headings = [int(h.name[1]) for h in soup.find_all(re.compile("^h[1-6]$"))]
    html(
        "headings",
        "Starts at H1 with no skipped levels",
        bool(
            headings
            and headings[0] == 1
            and all(y <= x + 1 for x, y in zip(headings, headings[1:]))
        ),
        excerpt="Heading levels " + str(headings[:30]),
    )
    canonical = soup.select_one("link[rel~=canonical][href]")
    html(
        "canonical",
        "Canonical link declared",
        bool(canonical and canonical["href"].strip()),
    )
    if canonical and canonical["href"].strip():
        try:
            target = safe_url(canonical["href"].strip(), src)
            emit(
                "canonical_target",
                "Same-host canonical target",
                target,
                src,
                method="HTML",
                detail="URL reference only. Destination not requested.",
            )
        except NETWORK:
            emit(
                "canonical_target",
                "Canonical target outside scope",
                None,
                src,
                method="HTML",
                state=UNKNOWN,
            )
    structured = soup.select('script[type="application/ld+json"],[itemscope],[typeof]')
    html("structured", "Structured markup present", bool(structured))
    # Only retain bounded, public commercial fields. Never persist contact addresses.
    entities = []
    for script in soup.select('script[type="application/ld+json"]')[:10]:
        try:
            obj = json.loads(script.string or "")
            for element in (obj if isinstance(obj, list) else [obj])[:50]:
                if isinstance(element, dict):
                    entities.append(element)
                    if isinstance(element.get("@graph"), list):
                        entities.extend(
                            x for x in element["@graph"][:50] if isinstance(x, dict)
                        )
        except (ValueError, RecursionError):
            continue

    def commercial(k, title, items):
        html(k, title, items[:10] or None, None, "Verified" if items else UNKNOWN)

    services = []
    prices = []
    ratings = []
    hours = []
    for entity in entities:
        kind = entity.get("@type")
        if kind in ("Service", "Product"):
            name = entity.get("name")
            if isinstance(name, str) and re.fullmatch(r"[\w .&/-]{1,80}", name):
                services.append(name)
                offer = entity.get("offers", {})
                if (
                    isinstance(offer, dict)
                    and re.fullmatch("[A-Z]{3}", str(offer.get("priceCurrency")))
                    and re.fullmatch(r"\d{1,9}(\.\d{1,2})?", str(offer.get("price")))
                ):
                    prices.append(f"{name} · {offer['priceCurrency']} {offer['price']}")
        rating = entity.get("aggregateRating")
        if isinstance(rating, dict) and re.fullmatch(
            r"\d{1,3}(\.\d{1,3})?", str(rating.get("ratingValue"))
        ):
            ratings.append(str(rating["ratingValue"]))
        if entity.get("openingHours") or entity.get("openingHoursSpecification"):
            hours.append(True)
    commercial("services", "Published product or service labels", services)
    commercial(
        "prices",
        "Published offers · compare identical items and currencies only",
        prices,
    )
    commercial(
        "reviews",
        "Publisher-declared rating values · not independently verified",
        ratings,
    )
    has(
        "hours",
        "Opening hours markup",
        hours or soup.select_one("[itemprop=openingHours]"),
    )
    links = soup.find_all("a", href=True)
    hrefs = [a["href"].strip().lower() for a in links]

    def matches(pattern):
        return any(re.search(pattern, h) for h in hrefs)

    def social(domains):
        found = set()
        for h in hrefs:
            try:
                host = httpx.URL(h).host
            except httpx.InvalidURL:
                continue
            for domain in domains:
                if host == domain or host.endswith("." + domain):
                    found.add(domain)
        return sorted(found)

    for code, label, domains in [
        (
            "social",
            "Social link domains",
            [
                "instagram.com",
                "facebook.com",
                "linkedin.com",
                "x.com",
                "youtube.com",
                "tiktok.com",
            ],
        ),
        (
            "profile",
            "Public profile link domains",
            ["maps.google.com", "maps.app.goo.gl", "g.page", "tripadvisor.com"],
        ),
        ("whatsapp", "WhatsApp link", ["wa.me", "whatsapp.com"]),
    ]:
        found = social(domains)
        has(code, label, found, ", ".join(found))
    tel = matches("^tel:.+")
    email = matches("^mailto:.+")
    summary["contact_link"] = tel or email
    has("telephone", "Published telephone link", tel)
    has("email", "Published email link", email)
    has(
        "contact",
        "Public contact link",
        tel or email or social(["wa.me", "whatsapp.com"]),
    )
    has("contact_page", "Contact page link", matches(r"[/_-](contact|enquir)"))
    has(
        "catalogue",
        "Catalogue link or product markup",
        matches(r"/(catalog|products|shop)")
        or any(e.get("@type") == "Product" for e in entities),
    )
    has("booking", "Booking link indicator", matches(r"/(book|reserv|appointment)"))
    has("commerce", "Cart or checkout indicator", matches(r"/(cart|checkout|basket)"))
    has(
        "enquiry",
        "Possible enquiry form",
        soup.select_one("form textarea,form input[type=email]"),
    )
    emit(
        "styles",
        "External stylesheet references",
        len(soup.select("link[rel~=stylesheet]")),
        src,
        method="HTML",
        detail="Reference count only, not a measured rendering cost",
    )
    emit(
        "scripts",
        "External script references",
        len(soup.select("script[src]")),
        src,
        method="HTML",
        detail="Scripts were not fetched or executed",
    )
    controls = soup.select(
        "input:not([type=hidden]):not([type=submit]),textarea,select"
    )
    ids = {t["for"] for t in soup.select("label[for]")}
    unlabelled = sum(
        not (
            c.get("aria-label")
            or c.get("aria-labelledby")
            or c.get("id") in ids
            or c.find_parent("label")
        )
        for c in controls
    )
    html(
        "labels",
        "Controls without common label markers",
        unlabelled,
        0,
        "Verified" if controls else NA,
    )
    try:
        sm = reader.get(urljoin(src, "/sitemap.xml"))
        ok = sm["status"] == 200 and bool(
            re.search(rb"<(urlset|sitemapindex)\b", sm["body"])
        )
        emit(
            "sitemap",
            "Sitemap root marker",
            sm["status"],
            sm["source"],
            state="Verified" if ok else UNKNOWN,
            passed=True if ok else None,
        )
    except NETWORK:
        emit("sitemap", "Sitemap check", None, urljoin(src, "/sitemap.xml"), state=FAIL)
    has_base = bool(soup.find("base", href=True))
    for code, tags, attr in [
        ("links", links, "href"),
        ("images", soup.select("img[src]"), "src"),
    ]:
        targets = []
        for tag in tags:
            if len(targets) >= config.samples:
                break
            raw = tag[attr].strip()
            if (
                not raw
                or raw.startswith(("#", "?"))
                or re.search(
                    r"logout|signout|delete|unsubscribe|remove|activate|confirm|admin|login|checkout|cart|reset|\.php/|token",
                    raw,
                    re.I,
                )
            ):
                continue
            try:
                target = safe_url(raw, src)
                if target != src and target not in targets and not has_base:
                    targets.append(target)
            except NETWORK:
                continue
        broken = []
        checked = 0
        for target in targets:
            try:
                child = reader.get(target)
                status = child["status"]
                if status in (404, 410):
                    broken.append(f"{status} {child['source']}")
                elif status == 200 and (
                    code == "links" or child["type"].startswith("image/")
                ):
                    checked += 1
                else:
                    emit(
                        "sample", "Inconclusive " + code, status, target, state=UNKNOWN
                    )
                emit("sample_status", "Sampled " + code, status, child["source"])
            except NETWORK:
                emit("sample", "Could not check " + code, None, target, state=FAIL)
        state = "Verified" if broken or checked else NA if not tags else UNKNOWN
        emit(
            code,
            "Broken sampled " + code,
            len(broken) if state == "Verified" else None,
            src,
            state=state,
            expected=0,
            passed=not broken if state == "Verified" else None,
            excerpt="; ".join(broken)
            or f"{checked} successful of {len(targets)} sampled",
        )
    if not page["https"] and not reader.stopped:
        probe = "https://" + src.split("://", 1)[1]
        try:
            secure = reader.get(probe)
            emit(
                "secure_variant",
                "HTTPS alternate URL status",
                secure["status"],
                secure["source"],
                detail="TLS handshake and hostname validated by HTTPX",
            )
        except NETWORK:
            emit(
                "secure_variant",
                "HTTPS alternate URL",
                None,
                probe,
                state=FAIL,
                detail="Could not confirm HTTPS, no negative inference",
            )
    progress(13)
    if browser:
        try:
            overflow = mobile.measure(body)
            emit(
                "overflow",
                "Offline horizontal overflow (px)",
                overflow,
                src,
                method="Chromium",
                expected=0,
                passed=overflow == 0,
                detail="390 px inert snapshot. No external styles, assets or scripts. Recheck on a real device.",
            )
        except Exception:
            emit(
                "overflow",
                "Offline horizontal overflow (px)",
                None,
                src,
                method="Chromium",
                state=FAIL,
            )
    else:
        emit(
            "overflow",
            "Offline horizontal overflow (px)",
            None,
            src,
            method="Chromium",
            state=UNKNOWN,
            detail="Browser measurement not requested",
        )
    return finish()
