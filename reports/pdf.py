from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def render(d):
    stream = BytesIO()
    styles = getSampleStyleSheet()

    def line(s, style="BodyText"):
        return Paragraph(escape(s), styles[style])

    title = styles["Heading1"]
    title.textColor = "#106956"
    flow = [
        line(d["agency"], "Heading1"),
        line(f"{d['kind']} #{d['id']:06}   /   {d['created'][:10]}", "Heading2"),
        line("Prepared for " + d["name"], "Heading3"),
        Spacer(1, 18),
    ]
    flow.extend(line(s) if s else Spacer(1, 10) for s in d["body"].splitlines())
    if d["kind"] != "Outreach":
        flow.append(
            line("Total    R {:,}.{:02}".format(*divmod(d["cents"], 100)), "Heading2")
        )
        if d["kind"] != "Invoice":
            flow.extend(
                [
                    Spacer(1, 30),
                    line(
                        "Accepted by ________________________     Date __________________"
                    ),
                ]
            )
    SimpleDocTemplate(stream).build(flow)
    return stream.getvalue()


def intelligence_pdf(a):
    stream = BytesIO()
    styles = getSampleStyleSheet()

    def line(v, kind="BodyText"):
        return Paragraph(escape(str(v)), styles[kind])

    flow = [
        line("Khoding Technologies · Intelligence", "Heading1"),
        line(a["name"], "Heading2"),
        line(f"Audit {a['id']} · {a['created']} UTC · {a['state']}"),
        line(a["url"]),
        line(
            "Limited sample only. No compliance, conversion or revenue prediction. Offline layout excludes external assets."
        ),
    ]
    for group, m in a["scores"].items():
        flow.append(
            line(
                f"{group} · score {m['score'] if m['score'] is not None else 'unknown'} · coverage {m['coverage']} · confidence {m['confidence']}"
            )
        )
    for f in a["findings"]:
        flow.extend(
            [
                line(f"#{f['id']} {f['title']} · {f['state']}", "Heading3"),
                line(f"{f['method']} · {f['observed']} · {f['source']}"),
                line(f["description"]),
                line(f["excerpt"]),
                line(
                    f"Observed {f['value']} · expected {f['expected']} · confidence {f['confidence']} · severity {f['severity']}"
                ),
                line(f["action"]),
            ]
        )
        if o := f.get("opportunity"):
            price = "Unpriced" if o["cents"] is None else "R %.2f" % (o["cents"] / 100)
            flow.extend(
                [
                    line(
                        f"{o['service']} · {o['priority']} · "
                        + ("Approved" if o["approved"] else "Pending approval"),
                        "Heading3",
                    ),
                    line(o["relevance"]),
                    line(
                        f"{o['deliverables']} · estimated {o['effort']} · indicative {price}"
                    ),
                ]
            )
    SimpleDocTemplate(stream).build(flow)
    return stream.getvalue()
