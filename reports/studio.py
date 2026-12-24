"""Pure document composition and bounded, local-only exports."""

import base64
import struct
import textwrap
from decimal import Decimal
from html import escape
from io import BytesIO
from typing import Literal

from pydantic import Field
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

from backend.team import check
from intelligence.commercial import Input, Money, Reason, cents

messages = ["Email", "WhatsApp", "SMS", "Telephone", "In-person"]
purposes = [
    "Introduction",
    "Permission request",
    "Business enquiry",
    "Proposal introduction",
    "Meeting request",
    "Quotation follow-up",
    "Negotiation response",
    "Onboarding message",
    "Renewal reminder",
    "Retention",
]
tones = ["Professional", "Friendly", "Concise", "Formal"]
sections = {
    "Proposal": "Executive summary|Understanding your business|Verified findings|Commercial opportunities|Recommended solutions|Service deliverables|Implementation plan|Proposed timeline|Indicative investment|Responsibilities|Assumptions and exclusions|Next steps|Acceptance|Supporting evidence",
    "Quotation": "Scope|Payment terms|Assumptions and exclusions|Acceptance",
    "Intelligence report": "Business overview|Verified findings|Commercial opportunities|Supporting evidence",
    "Presentation": "Agency introduction|Business overview|Verified findings|Proposed improvements|Recommended solutions|Roadmap|Indicative investment|Next steps",
    "Draft agreement": "Parties|Scope|Service deliverables|Contract duration|Fees|Payment terms|Customer responsibilities|Agency responsibilities|Advertising expenditure|Confidentiality|Data protection|Intellectual property|Termination|Dispute resolution|Acceptance",
    "Scope of work": "Scope|Service deliverables|Milestones|Proposed timeline|Assigned team|Dependencies|Acceptance criteria|Revision limits|Exclusions|Change requests",
    "Onboarding": "Scope|Service deliverables|Customer responsibilities|Kickoff|Milestones|Next steps",
    "Meeting summary": "Participants|Discussion|Decisions|Next steps",
    "Progress report": "Reporting period|Completed work|Evidence|Open items|Next steps",
}
objections = {
    "Not interested": "Thank them and stop. Record any opt-out immediately.",
    "No budget": "Respect the limit. Do not press for a commitment.",
    "Existing provider": "Acknowledge their arrangement and close if no help is needed.",
    "More information": "Ask which details matter and agree a permitted channel.",
    "Management": "Ask about the decision process without seeking private details.",
    "Contact later": "Confirm permission, channel and timing before recording a task.",
    "Quotation": "Clarify scope and request internal price review.",
    "Demonstration": "Agree a relevant example and a suitable time.",
}
guide = {
    "Lead research": "Verify identity, public sources and dates. Check audit permission.",
    "Qualification": "Review evidence coverage, suitability, capacity and duplicates.",
    "Proposal": "Confirm current findings, deliverables, exclusions and prices.",
    "Compliance": "Verify purpose, channel, lawful basis and suppression. Stop on uncertainty.",
    "Meeting": "Agree an agenda. Record only actual outcomes.",
    "Negotiation": "Preserve each offer and obtain discount approval.",
    "Acceptance": "Verify the authorised decision maker and record a reference.",
    "Onboarding": "Confirm scope, assets, dates, manager and payment arrangements.",
    "Follow-up": "Check permission again. Schedule a local task only.",
    "Objections": "\n".join(k + " — " + v for k, v in objections.items()),
}


class Brand(Input):
    name: Reason
    trading: str = ""
    registration: str = ""
    address: str = ""
    telephone: str = ""
    email: str = ""
    website: str = ""
    colour: str = Field(default="#126452", pattern=r"^#[0-9A-Fa-f]{6}$")
    footer: str = Field(default="", max_length=90)
    representative: str = ""
    terms: str = ""
    payment: str = ""
    tax_reference: str = ""
    vat: Money = Decimal(0)
    logo: str = Field(default="", max_length=35000)
    capacity: Money | None = None


def logo(value):
    """Only exact BITMAPINFOHEADER 24-bit uncompressed BMP. No file APIs."""
    if not value:
        return []
    try:
        raw = base64.b64decode(value, validate=True)
    except ValueError:
        raw = b""
    error = "Use a plain 24-bit BMP up to 96 × 64 pixels"
    check(len(raw) >= 54 and raw[:2] == b"BM", error, 400)
    size, res, offset, header, w, h, planes, bits, compression = struct.unpack_from(
        "<IIIIiiHHI", raw, 2
    )
    stride = (w * 3 + 3) // 4 * 4
    check(
        0 < w <= 96
        and 0 < h <= 64
        and size == len(raw) == 54 + h * stride
        and (res, offset, header, planes, bits, compression) == (0, 54, 40, 1, 24, 0),
        error,
        400,
    )
    spans = []
    for y in range(h):
        for x in range(w):
            i = 54 + (h - y - 1) * stride + x * 3
            color = "#" + raw[i : i + 3][::-1].hex()
            if x and spans[-1][3] == color:
                spans[-1][2] += 1
            else:
                spans.append([x, y, 1, color])
    return spans


class Line(Input):
    label: str = Field(min_length=1, max_length=160)
    kind: Literal["Setup", "Monthly", "Third party", "Advertising"] = "Setup"
    quantity: int = Field(ge=1, le=1000, default=1)
    unit: Money
    discount: Money = Decimal(0)
    optional: bool = False


def zar(n):
    return "R {:,.2f}".format(Decimal(n) / 100)


def totals(items, months, rate):
    sums = {k: 0 for k in ["Setup", "Monthly", "Third party", "Advertising"]}
    lines = []
    for item in items:
        amount = cents(item.unit) * item.quantity
        discount = cents(item.discount)
        check(discount <= amount, "Line discount exceeds its subtotal", 400)
        value = amount - discount
        if not item.optional:
            sums[item.kind] += value
        lines.append(
            f"{'Optional · excluded · ' if item.optional else ''}{item.label} · {item.kind} · {item.quantity} × {zar(cents(item.unit))} less {zar(discount)} = {zar(value)}"
        )
    agency = sums["Setup"] + sums["Monthly"] * months
    tax = cents(Decimal(agency) * Decimal(rate) / 10000)
    return dict(
        **sums,
        agency=agency,
        tax=tax,
        total=agency + tax + sums["Advertising"] + sums["Third party"],
        lines=lines,
    )


def compose(d, b, brand, matched, package, kind):
    name = b["name"]
    identity = " · ".join(
        filter(None, [name, b["industry"], b["location"], b["town"], b["province"]])
    )
    evidence = {}
    for m in matched:
        for f in m["evidence"]:
            evidence[f["id"]] = f
    verified = "\n".join(
        f"{f['title']} · {f['source']} · {f['observed']}" for f in evidence.values()
    )
    accepted = [m for m in matched if m["decision"] == "Accepted"]
    services = "\n".join(
        m["name"] + " — " + (m["amendment"].get("scope") or m["deliverables"])
        for m in accepted
    )
    if kind in messages:
        greeting = dict(
            Professional="Hello", Friendly="Hi", Concise="Hello", Formal="Dear"
        )[d.tone]
        prompts = [
            "May I introduce our services and ask about your priorities?",
            "Would you like information about our services?",
            "Which business needs are you currently reviewing?",
            "May I share a proposal for your review?",
            "Would a short meeting be useful?",
            "Would you like to discuss a quotation?",
            "Which commercial terms would you like to review?",
            "Could we confirm the onboarding requirements?",
            "Would a renewal review be useful?",
            "What could we improve about our service?",
        ]
        parts = [
            f"{greeting} {name} team,",
            brand.name,
            prompts[purposes.index(d.purpose)],
        ]
        if d.tone != "Concise" and kind != "SMS":
            parts.extend([verified, services])
        parts.append("Please let us know if you prefer no further contact.")
        if kind in ("Telephone", "In-person"):
            parts.extend(
                [
                    "## Preparation · internal",
                    identity,
                    d.purpose,
                    "## Discovery questions",
                    "What is working well? Which priorities need attention?",
                    "## Objections",
                    guide["Objections"],
                    "## Next steps",
                    "Ask whether a meeting is welcome. Record the actual outcome in Sales CRM.",
                ]
            )
        return "\n\n".join(x for x in parts if x)
    price = ""
    if package:
        e = package["estimate"]
        price = f"{package['input']['name']} v{d.package} · {package['input']['months']} months · setup {zar(e['once'])} · monthly {zar(e['monthly'])} · agency total {zar(e['contract'])} · advertising {zar(e['advertising'])} · third party {zar(e['third_party'])}"
        services = "\n".join(
            x["name"] + " — " + x["deliverables"]
            for x in package["services"]
            if x["id"] in package["input"]["selected"]
        )
        if package["input"].get("scope"):
            services += "\n" + package["input"]["scope"]
    fields = {
        "Executive summary": f"{brand.name} proposes the following work for {name}, subject to agreement on scope and timing.",
        "Agency introduction": brand.trading or brand.name,
        "Understanding your business": identity,
        "Business overview": identity,
        "Verified findings": verified,
        "Commercial opportunities": "\n".join(m["reason"] for m in accepted),
        "Recommended solutions": services,
        "Proposed improvements": services,
        "Service deliverables": services,
        "Scope": services,
        "Indicative investment": price,
        "Fees": price,
        "Contract duration": f"{package['input']['months']} months" if package else "",
        "Advertising expenditure": zar(package["estimate"]["advertising"])
        if package
        else "",
        "Proposed timeline": f"Service term of {package['input']['months']} months. Milestones subject to confirmation."
        if package
        else "",
        "Implementation plan": "Confirm scope and resources, agree delivery milestones, then review completed work against the agreed criteria.",
        "Responsibilities": "The agency will coordinate delivery. The customer will identify an authorised reviewer and confirm required access.",
        "Roadmap": "Scope review · milestone planning · delivery · customer review",
        "Parties": brand.name + " / " + name,
        "Payment terms": brand.payment,
        "Assumptions and exclusions": brand.terms,
        "Acceptance": "Name __________________    Date ____________",
        "Supporting evidence": verified,
        "Next steps": "Review scope, fees and timing before deciding.",
    }
    return "\n\n".join(
        "## " + k + "\n" + (fields.get(k) or "To be confirmed")
        for k in sections[kind].split("|")
    )


def blocks(x):
    d = x["content"]
    b = x["brand"]
    yield True, b["name"]
    yield (
        False,
        " · ".join(
            b[k]
            for k in (
                "trading",
                "registration",
                "address",
                "telephone",
                "email",
                "website",
                "representative",
            )
            if b.get(k)
        ),
    )
    yield True, x["kind"] + "   /   " + x["number"]
    yield (
        False,
        f"Prepared for {x['customer']}   ·   {x['created'][:10]}   ·   {x['state']}",
    )
    if d["expiry"]:
        yield False, "Valid through " + d["expiry"]
    if x["kind"] == "Draft agreement":
        yield True, "Draft only · independent legal review required"
    for line in d["body"].splitlines():
        yield line.startswith("## "), line.removeprefix("## ")
    if x["kind"] == "Quotation":
        t = x["totals"]
        yield True, "Quotation · ZAR"
        for l in t["lines"]:
            yield False, l
        for k in ("Setup", "Monthly", "Third party", "Advertising"):
            yield False, k + "   " + zar(t[k])
        yield False, f"Agency fees over {d['months']} months   {zar(t['agency'])}"
        yield False, f"VAT on agency fees ({b['vat']}%)   {zar(t['tax'])}"
        yield True, "Total payable over term   " + zar(t["total"])
    yield False, b["footer"]


def export(x, fmt):
    content = list(blocks(x))
    check(
        sum(len(v) for _, v in content) < 36000 and len(content) < 600,
        "Shorten document for export",
        400,
    )
    if fmt == "txt":
        return "\n".join(v for _, v in content).encode()
    color = x["brand"]["colour"]
    pixels = logo(x["brand"]["logo"])
    if fmt == "html":
        mark = "".join(
            f'<rect x="{i}" y="{j}" width="{w}" height="1" fill="{k}"/>'
            for i, j, w, k in pixels
        )
        return (
            """<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'"><title>Commercial document</title>"""
            + f"<style>body{{margin:6% auto;padding:2em;max-width:46em;font:16px/1.6 system-ui;color:#17243b;overflow-wrap:anywhere;border-top:6px solid {color}}} h2{{break-after:avoid}} p{{white-space:pre-wrap}} @page{{size:A4}}</style>"
            + (f'<svg width="96" height="64">{mark}</svg>' if mark else "")
            + "".join(
                ("<h2>" + escape(v) + "</h2>") if h else "<p>" + escape(v) + "</p>"
                for h, v in content
            )
            + "</html>"
        ).encode()
    buf = BytesIO()
    pdf = Canvas(buf, pagesize=(595, 842), pageCompression=1)

    def page():
        check(pdf.getPageNumber() <= 40, "Document exceeds 40 pages", 400)
        pdf.setFillColor(HexColor(color))
        pdf.rect(42, 798, 510, 5, fill=1, stroke=0)
        pdf.setFillColor(HexColor("#475569"))
        pdf.setFont("Helvetica", 9)
        pdf.drawString(42, 28, x["number"] + "   /   " + x["state"])
        pdf.drawRightString(550, 28, str(pdf.getPageNumber()))
        return 765

    y = page()
    for i, j, w, k in pixels:
        pdf.setFillColor(HexColor(k))
        pdf.rect(42 + i, y - j, w, 1, fill=1, stroke=0)
    if pixels:
        y -= 90
    for n, (heading, v) in enumerate(content):
        if n == 2 and x["kind"] == "Proposal":
            y -= 112
            pdf.setFillColor(HexColor(color))
            pdf.rect(42, y + 25, 74, 5, stroke=0, fill=1)
            pdf.setFillColor(HexColor("#14243b"))
            pdf.setFont("Helvetica-Bold", 30)
            pdf.drawString(42, y - 20, "Business proposal")
            y -= 58
        if n == 4 and x["kind"] == "Proposal":
            pdf.showPage()
            y = page()
        if heading:
            y -= 10
        for line in textwrap.wrap(v, width=34 if heading else 65) or [""]:
            if y < 65:
                pdf.showPage()
                y = page()
            pdf.setFillColor(HexColor("#14243b" if heading else "#334155"))
            pdf.setFont(
                "Helvetica-Bold" if heading else "Helvetica", 14 if heading else 10
            )
            pdf.drawString(42, y, line)
            y -= 21 if heading else 15
    pdf.save()
    return buf.getvalue()
