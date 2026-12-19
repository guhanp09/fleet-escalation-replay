"""Produce a one-page printable sponsor memo from the replay. Optional ReportLab dependency."""

from pathlib import Path
import json
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent
raw = json.loads((ROOT / "docs/replay.json").read_text())
p = raw["later"]["policies"]
trial = p["20g"]
base = p["0"]["reviews"]
slow = p["30g"]
peak = max(raw["later"]["days"], key=lambda day: day["policies"]["0"]["reviews"])
w, h = A4
left, right = 40, w - 40
ink = "#102d3b"
teal = "#006858"
grey = "#475e6b"
paper = "#e5f2ec"
edge = "#c2d1d3"
brown = "#963f21"
out = Canvas(str(ROOT / "docs/decision.pdf"), pagesize=A4, invariant=1)
out.setTitle("Fleet escalation pilot decision")
out.setAuthor("Guhan Purushothaman")


def draw(x, top, text, size=11, font="Helvetica", color=ink, align="left", limit=None):
    width = stringWidth(text, font, size)
    if limit is not None:
        assert width <= limit, (text, width)
    if align == "right":
        x -= width
    assert x >= left - 1 and x + width <= right + 1 and 0 < top < h - 25, (
        x,
        top,
        width,
        text,
    )
    out.setFont(font, size)
    out.setFillColor(HexColor(color))
    out.drawString(x, h - top, text)


def lines(x, top, width, text, size=11.6, leading=15.4, color=ink):
    line = ""
    for word in text.split():
        fresh = (line + " " + word).strip()
        if stringWidth(fresh, "Helvetica", size) > width:
            draw(x, top, line, size, color=color)
            line, top = word, top + leading
        else:
            line = fresh
    if line:
        draw(x, top, line, size, color=color)
    return top


def rule(top):
    out.setStrokeColor(HexColor(edge))
    out.setLineWidth(0.7)
    out.line(left, h - top, right, h - top)


def label(top, text):
    draw(left, top, text, 10, "Helvetica-Bold", teal)


def link(x, y, text, url):
    draw(x, y, text, 10, "Helvetica-Bold", teal)
    extent = stringWidth(text, "Helvetica-Bold", 10)
    out.linkURL(url, (x, h - y - 3, x + extent, h - y + 10), relative=0)
    out.setLineWidth(0.6)
    out.setStrokeColor(HexColor(teal))
    out.line(x, h - y - 2, x + extent, h - y - 2)


label(43, "FLEET OPERATIONS    /    PILOT DECISION")
draw(right, 43, "Guhan Purushothaman", 10, "Helvetica", grey, align="right")
draw(left, 87, "When machines leave the cluster", 32, "Times-Bold")
assert (
    lines(
        left,
        114,
        right - left,
        "Test a 20-minute wait for isolated removals alongside live alerts. Open a shared review as soon as 10 machines on one platform leave within five minutes and remain absent.",
        12.5,
        17,
    )
    < 143
)
rule(154)
label(179, "DECISION BASIS     /     TRACE DAYS 15-29")
for x, cap in zip(
    [left, 335, 438, right], ["Proposed rule", "Reviews", "On time", "Late"]
):
    draw(
        x, 204, cap, 10, "Helvetica-Bold", grey, align="left" if x == left else "right"
    )
for i, (k, title) in enumerate(
    [
        ("0", "Open a review for each removal"),
        ("20", "Wait 20 minutes"),
        ("20g", "Wait 20 minutes and group bursts"),
        ("30g", "Wait 30 minutes and group bursts"),
    ]
):
    item = p[k]
    top = 232 + i * 30
    if k == "20g":
        out.setFillColor(HexColor(paper))
        out.rect(left - 6, h - top - 9, right - left + 12, 28, stroke=0, fill=1)
    bold = "Helvetica-Bold" if k == "20g" else "Helvetica"
    colour = teal if k == "20g" else ink
    draw(left, top, title, 11.5, bold, colour, limit=230)
    for x, count in [
        (335, item["reviews"]),
        (438, item["onTime"]),
        (right, item["long"] - item["onTime"]),
    ]:
        draw(
            x,
            top,
            f"{count:,}",
            11.5,
            bold,
            brown if x == right and count else colour,
            align="right",
        )
rule(334)
assert (
    lines(
        left,
        351,
        right - left,
        f"On time means a flag within 20 minutes for an absence lasting more than six hours. All {trial['long']} prolonged cases appear in the timing columns. The review count covers all {base:,} eligible removals.",
        10,
        13,
        grey,
    )
    < 380
)
draw(left, 404, "Why stop at 20 minutes?", 20, "Times-Bold")
diff = 100 * (1 - trial["reviews"] / base)
assert (
    lines(
        left,
        425,
        right - left,
        f"The 20-minute rule with burst grouping cuts simulated reviews by {diff:.1f}%. Waiting ten more minutes saves only {trial['reviews'] - slow['reviews']} extra reviews and puts {slow['long'] - slow['onTime']} prolonged absences past the deadline.",
    )
    < 464
)
assert (
    lines(
        left,
        476,
        right - left,
        f"Day {peak['day']} is the stress test. The rule combines {peak['policies']['20g']['overrides']} removals into {peak['policies']['20g']['groups']} shared reviews. One person may still have to investigate every machine. Measure analyst minutes per 100 removals before changing the live queue.",
    )
    < 516
)
rule(531)
label(556, "TWO-WEEK SHADOW PILOT")
for top, title, body in [
    (
        583,
        "Before day 1",
        "Service owners verify site tags and exclude planned maintenance. Keep critical incidents on the immediate path.",
    ),
    (
        634,
        "Each shift",
        "Operations reconciles every machine with the source feed. Stop if a case is missed, a group crosses sites or a handoff has no owner.",
    ),
    (
        685,
        "Days 7 and 14",
        "The program lead compares matched shifts. Ask the sponsor to expand only if analyst time falls at least 20% with no late prolonged cases.",
    ),
]:
    draw(left, top, title, 11, "Helvetica-Bold")
    assert lines(153, top, right - 153, body, 11, 14.5) <= top + 30
rule(733)
assert (
    lines(
        left,
        751,
        right - left,
        "Independent simulation using Google's public May 2011 Borg trace. Cluster membership changes alone cannot establish hardware failure, staffing savings or demand for parts. Thresholds and pilot roles are proposed.",
        9.6,
        13,
        grey,
    )
    <= 778
)
link(
    left,
    798,
    "Interactive replay",
    "https://guhanp09.github.io/fleet-escalation-replay/",
)
link(
    174,
    798,
    "Program plan",
    "https://github.com/guhanp09/fleet-escalation-replay/blob/main/OPERATIONS.md",
)
link(
    288,
    798,
    "Wilkes and Reiss, ClusterData2011",
    "https://github.com/google/cluster-data/blob/master/ClusterData2011_2.md",
)
link(499, 798, "CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")
out.showPage()
out.save()
