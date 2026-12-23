from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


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
