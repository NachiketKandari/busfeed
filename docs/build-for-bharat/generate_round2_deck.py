"""Render the BusFeed Round 2 business deck (text-first) to PDF.

Usage:
    python docs/build-for-bharat/generate_round2_deck.py

Requires reportlab (docs/requirements-deck.txt). No images are used: the
submission reads the text, so every page is copy, tables and numbers.

Sources and assumptions are on the last page. Numbers marked "assumption" are
ours; everything else carries a source and a date.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import inch
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

OUT = Path(__file__).with_name("BusFeed_Round2_Business_Deck.pdf")
W, H = 13.333 * inch, 7.5 * inch
M = 0.62 * inch
CW = W - 2 * M
BOTTOM = 0.52 * inch

CREAM = HexColor("#F4F0E7")
SURFACE = HexColor("#FFFDF8")
INK = HexColor("#17251E")
MUTED = HexColor("#6F7B73")
FOREST = HexColor("#0D3529")
GREEN = HexColor("#2B7A5B")
GREEN_SOFT = HexColor("#E6EFE8")
LINE = HexColor("#DCD3C3")
AMBER = HexColor("#D9772C")
RED = HexColor("#B44A34")

SERIF = "Times-Bold"
SANS = "Helvetica"
SANS_B = "Helvetica-Bold"
SANS_I = "Helvetica-Oblique"

PAGE = 0
WARNINGS: list[str] = []


def clean(text: str) -> str:
    return (
        text.replace("\u20b9", "Rs ")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2192", "->")
        .replace("\u2265", ">=")
        .replace("\u2264", "<=")
        .replace("\u00d7", "x")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )


def para(
    c: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    width: float,
    size: float = 13,
    leading: float | None = None,
    font: str = SANS,
    color=INK,
    align: int = 0,
) -> float:
    style = ParagraphStyle(
        "p",
        fontName=font,
        fontSize=size,
        leading=leading or size * 1.35,
        textColor=color,
        alignment=align,
        spaceAfter=0,
        spaceBefore=0,
    )
    p = Paragraph(clean(text), style)
    _, h = p.wrap(width, H)
    p.drawOn(c, x, y - h)
    return y - h


def background(c: canvas.Canvas) -> None:
    c.setFillColor(CREAM)
    c.rect(0, 0, W, H, stroke=0, fill=1)


def header(c: canvas.Canvas, kicker: str, title: str, number: int) -> float:
    global PAGE
    PAGE = number
    c.setFillColor(GREEN)
    c.setFont(SANS_B, 8.4)
    c.drawString(M, H - 0.52 * inch, clean(kicker.upper()))
    c.setFillColor(MUTED)
    c.setFont(SANS, 8.4)
    c.drawRightString(W - M, H - 0.52 * inch, f"{number:02d}")

    c.setFillColor(INK)
    y = H - 0.86 * inch
    p = Paragraph(
        clean(title),
        ParagraphStyle(
            "t",
            fontName=SERIF,
            fontSize=27,
            leading=31,
            textColor=INK,
        ),
    )
    _, th = p.wrap(CW, H)
    p.drawOn(c, M, y - th)
    y -= th

    c.setStrokeColor(LINE)
    c.setLineWidth(0.9)
    c.line(M, y - 0.12 * inch, W - M, y - 0.12 * inch)
    return y - 0.30 * inch


def check(y: float, label: str) -> None:
    if y < BOTTOM + 0.05 * inch:
        WARNINGS.append(f"slide {PAGE}: content reaches {y / inch:.2f}in ({label})")


def bullets(
    c: canvas.Canvas,
    items: list[str],
    x: float,
    y: float,
    width: float,
    size: float = 13.2,
    leading: float | None = None,
    gap: float = 8,
    marker_color=GREEN,
    marker: str = "dot",
) -> float:
    leading = leading or size * 1.33
    for i, item in enumerate(items, start=1):
        if marker == "dot":
            c.setFillColor(marker_color)
            c.circle(x + 3.2, y - size * 0.34, 2.4, stroke=0, fill=1)
            tx = x + 15
        else:
            c.setFillColor(marker_color)
            c.setFont(SANS_B, size * 0.86)
            c.drawString(x, y - size * 0.86, f"{i}")
            tx = x + 19
        y2 = para(
            c,
            item,
            tx,
            y,
            width - (tx - x),
            size=size,
            leading=leading,
        )
        y = y2 - gap
    return y


def table(
    c: canvas.Canvas,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float],
    y: float,
    size: float = 9.6,
    header_size: float = 8.8,
    pad: float = 5.0,
    first_bold: bool = False,
    highlight_last: bool = False,
) -> float:
    widths = [w * inch for w in widths]
    x0 = M
    head_h = 0.30 * inch
    c.setFillColor(FOREST)
    c.rect(x0, y - head_h, sum(widths), head_h, stroke=0, fill=1)
    c.setFillColor(CREAM)
    c.setFont(SANS_B, header_size)
    x = x0
    for head, w in zip(headers, widths):
        c.drawString(x + 4, y - head_h + 8, clean(head.upper()))
        x += w
    y -= head_h

    for idx, row in enumerate(rows):
        cells = []
        max_h = 0.0
        for col_idx, (cell, w) in enumerate(zip(row, widths)):
            st = ParagraphStyle(
                "cell",
                fontName=SANS_B if (first_bold and col_idx == 0) else SANS,
                fontSize=size,
                leading=size * 1.32,
                textColor=INK,
            )
            p = Paragraph(clean(str(cell)), st)
            _, h = p.wrap(w - 9, H)
            cells.append((p, h))
            max_h = max(max_h, h)
        row_h = max_h + pad * 2
        fill = HexColor("#FBF8F0") if idx % 2 == 0 else SURFACE
        if highlight_last and idx == len(rows) - 1:
            fill = GREEN_SOFT
        c.setFillColor(fill)
        c.rect(x0, y - row_h, sum(widths), row_h, stroke=0, fill=1)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.4)
        c.line(x0, y - row_h, x0 + sum(widths), y - row_h)
        x = x0
        for (p, _), w in zip(cells, widths):
            p.drawOn(c, x + 4, y - pad - p.height + 1)
            x += w
        y -= row_h
    c.setStrokeColor(LINE)
    c.setLineWidth(0.9)
    c.line(x0, y, x0 + sum(widths), y)
    return y


def callout(c: canvas.Canvas, text: str, y: float, height: float = 0.60 * inch, color=GREEN) -> float:
    c.setFillColor(GREEN_SOFT)
    c.roundRect(M, y - height, CW, height, 6, stroke=0, fill=1)
    c.setFillColor(color)
    c.rect(M, y - height, 4, height, stroke=0, fill=1)
    para(
        c,
        text,
        M + 16,
        y - 0.12 * inch,
        CW - 32,
        size=12.2,
        leading=15.2,
        font=SANS_I,
        color=FOREST,
    )
    return y - height - 0.12 * inch


def stat_band(c: canvas.Canvas, stats: list[tuple[str, str]], y: float, height: float = 0.86 * inch) -> float:
    n = len(stats)
    gap = 0.14 * inch
    w = (CW - gap * (n - 1)) / n
    for i, (value, label) in enumerate(stats):
        x = M + i * (w + gap)
        c.setFillColor(SURFACE)
        c.roundRect(x, y - height, w, height, 4, stroke=0, fill=1)
        c.setFillColor(FOREST)
        c.setFont(SERIF, 20)
        c.drawString(x + 12, y - 0.36 * inch, clean(value))
        c.setFillColor(MUTED)
        c.setFont(SANS, 8.4)
        for j, line in enumerate(label.split("\n")):
            c.drawString(x + 12, y - 0.56 * inch - j * 0.14 * inch, clean(line))
    return y - height - 0.14 * inch


def title_slide(c: canvas.Canvas) -> None:
    background(c)
    c.setFillColor(FOREST)
    c.rect(0, 0, 0.34 * inch, H, stroke=0, fill=1)

    c.setFillColor(GREEN)
    c.setFont(SANS_B, 9.5)
    c.drawString(M, H - 0.70 * inch, "BUILD FOR BHARAT - ROUND 2")
    c.setFillColor(MUTED)
    c.setFont(SANS, 9.5)
    c.drawRightString(W - M, H - 0.70 * inch, "NOVEMBER 2026")

    c.setFillColor(INK)
    c.setFont(SERIF, 58)
    c.drawString(M, H - 2.05 * inch, "The trip ends.")
    c.setFillColor(GREEN)
    c.drawString(M, H - 2.80 * inch, "The call begins.")

    para(
        c,
        "BusFeed is the voice feedback layer for completed trips. "
        "It calls the rider minutes after they get off, in their language, "
        "and turns the answer into an operational record the operator did not have before.",
        M,
        H - 3.35 * inch,
        CW * 0.74,
        size=15.5,
        leading=22,
        color=INK,
    )

    c.setStrokeColor(LINE)
    c.setLineWidth(1)
    c.line(M, 2.05 * inch, W - M, 2.05 * inch)

    cols = [
        ("PROBLEM", "Feedback is not captured, so it is not fixed."),
        ("SOLUTION", "One call, minutes after the stop."),
        ("MARKET", "Rs 3,200 Cr of completed trips a year."),
        ("PLAN", "Buses first, then hotels, then flights."),
    ]
    x = M
    colw = CW / 4
    for kick, body in cols:
        c.setFillColor(GREEN)
        c.setFont(SANS_B, 8.2)
        c.drawString(x, 1.70 * inch, kick)
        para(c, body, x, 1.52 * inch, colw - 0.22 * inch, size=10.5, leading=13.4, color=MUTED)
        x += colw

    c.setFillColor(MUTED)
    c.setFont(SANS, 9)
    c.drawString(M, 0.62 * inch, "Nachiket Kandari  |  solo founder  |  public repo, live calls, 125 API tests")
    c.setFont(SANS_B, 9)
    c.setFillColor(FOREST)
    c.drawRightString(W - M, 0.62 * inch, "1 / 19")


def problem(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Problem", "Feedback dies at the door.", 2)

    bullets(
        c,
        [
            "<b>The moment a rider steps off, the operator loses the only person who knows how the trip went.</b> "
            "The app is closed. The form is unopened. The review, if it ever comes, arrives days later on Google, "
            "detached from the trip, the stop and the conductor.",
            "<b>So the operator manages complaints, not service.</b> He cannot tell whether the 6am Pune-Mumbai run "
            "is late every Tuesday, whether one driver is the problem, or whether the washroom at the stop is the "
            "reason people do not return.",
            "<b>The same gap exists in hotels, cabs and flights.</b> The transaction ends, a feedback channel opens, "
            "and the customer has already moved on. The industry calls it low engagement. It is a timing problem.",
            "<b>The cost is not the survey. It is the missing proof.</b> Without a trip-level record, the operator "
            "cannot show a corporate client, an aggregator listing or an insurer that service is improving.",
        ],
        M,
        y,
        CW * 0.60,
        size=13.2,
        leading=17.6,
        gap=14,
    )

    sx = M + CW * 0.635
    sw = CW * 0.365
    c.setFillColor(SURFACE)
    c.roundRect(sx, y - 3.55 * inch, sw, 3.55 * inch, 6, stroke=0, fill=1)
    c.setFillColor(GREEN)
    c.setFont(SANS_B, 8.6)
    c.drawString(sx + 16, y - 0.28 * inch, "WHO ANSWERS A FEEDBACK REQUEST?")
    rows = [
        ("Median CSAT survey", "7.5%"),
        ("SMS survey link", "8-14%"),
        ("Email survey", "9-14%"),
        ("AI voice call", "45-65%*"),
    ]
    yy = y - 0.72 * inch
    for label, value in rows:
        c.setFillColor(MUTED)
        c.setFont(SANS, 10)
        c.drawString(sx + 16, yy, label)
        c.setFillColor(FOREST if "*" not in value else GREEN)
        c.setFont(SERIF, 18)
        c.drawRightString(sx + sw - 16, yy - 5, value)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.4)
        c.line(sx + 16, yy - 12, sx + sw - 16, yy - 12)
        yy -= 0.50 * inch
    para(
        c,
        "*Vendor-reported range for AI voice surveys in India. The conservative "
        "planning number used in this deck is 65%, and the operator pays only for connected calls.",
        sx + 16,
        y - 3.08 * inch,
        sw - 32,
        size=7.8,
        leading=9.8,
        color=MUTED,
    )

    callout(
        c,
        "The problem is not that customers have no opinion. It is that we ask at the wrong moment, in the wrong medium.",
        BOTTOM + 0.18 * inch,
        height=0.56 * inch,
    )
    check(y - 3.95 * inch - 0.62 * inch, "problem")


def insight(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Insight", "The call that gets answered.", 3)

    para(
        c,
        "It is 11pm. You get out of a Rapido. Minutes later the phone rings, and you pick up even though you "
        "know it is an automated safety call. It might be about something you left behind. That is the whole idea: "
        "a call that arrives while the trip is still fresh is treated as a service, not a survey.",
        M,
        y,
        CW * 0.63,
        size=14.2,
        leading=20.2,
        color=INK,
    )

    items = [
        ("Timing", "The trip is still in the rider's head. A day later, it is a memory; a week later, it is gone."),
        ("Interruption", "A call demands a decision. A notification waits to be ignored."),
        ("Framing", "\"Did you reach safely?\" is a service message. \"Rate your experience\" is homework."),
        ("Effort", "Speaking is zero effort. Typing is work, especially after a night bus."),
        ("Language", "Hindi, Marathi, Hinglish - the way the rider actually talks, not the way a form is written."),
    ]
    yy = y - 1.60 * inch
    for label, body in items:
        c.setFillColor(GREEN)
        c.setFont(SANS_B, 10.2)
        c.drawString(M, yy, label.upper())
        para(c, body, M + 1.20 * inch, yy + 0.04 * inch, CW * 0.50, size=11.4, leading=14.4, color=INK)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.4)
        c.line(M, yy - 0.20 * inch, M + CW * 0.62, yy - 0.20 * inch)
        yy -= 0.53 * inch

    bx = M + CW * 0.655
    bw = CW * 0.345
    c.setFillColor(FOREST)
    c.roundRect(bx, y - 3.48 * inch, bw, 3.40 * inch, 8, stroke=0, fill=1)
    c.setFillColor(CREAM)
    c.setFont(SANS_B, 8.6)
    c.drawString(bx + 20, y - 0.28 * inch, "THE PATTERN, NOT THE SECTOR")
    para(
        c,
        "Rapido calls after a ride. Uber asks if you reached home. Hotels email at checkout. "
        "The trigger exists in every completed trip; almost nobody uses it to listen.",
        bx + 20,
        y - 0.66 * inch,
        bw - 40,
        size=13.2,
        leading=18.2,
        color=CREAM,
    )
    c.setStrokeColor(HexColor("#3C6B58"))
    c.setLineWidth(0.7)
    c.line(bx + 20, y - 2.30 * inch, bx + bw - 20, y - 2.30 * inch)
    para(
        c,
        "BusFeed starts with the bus because the trigger is the sharpest: a conductor marks the stop, "
        "and the people getting off are known by name and number.",
        bx + 20,
        y - 2.50 * inch,
        bw - 40,
        size=10.8,
        leading=14.4,
        color=HexColor("#CFE0D5"),
    )

    callout(c, "\"A call is a closed loop. A form is an open tab.\"", BOTTOM + 0.18 * inch, height=0.52 * inch)
    check(yy, "insight")


def solution(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Solution", "One loop: stop reached -> call -> record.", 4)

    steps = [
        ("01", "The booking carries the number and the consent.", "No rider app. No consent checkbox for the conductor. The operator already has the number because the ticket was sold."),
        ("02", "The conductor marks the stop.", "He says \"Talegaon reached\" or taps once. Every rider getting off there is now a call target."),
        ("03", "Eight minutes later, the phone rings.", "BusFeed calls each rider from the operator's number, in Hindi, Marathi or English."),
        ("04", "Four turns, five minutes maximum.", "Confirm the stop. Ask for a 1-5 rating. Ask what went well. Ask for one thing to fix."),
        ("05", "The webhook returns a structured record.", "Rating, issue, delay, callback intent, verbatim, transcript, recording - tied to the trip and the stop."),
        ("06", "Ops sees the trip, not a dashboard.", "Low ratings raise an alert. The wallet, minutes left and spend per call sit on the same screen."),
    ]
    colw = (CW - 0.30 * inch) / 2
    for i, (num, head, body) in enumerate(steps):
        col = i % 2
        row = i // 2
        x = M + col * (colw + 0.30 * inch)
        yy = y - row * 1.40 * inch
        c.setFillColor(GREEN)
        c.setFont(SERIF, 13)
        c.drawString(x, yy - 0.02 * inch, num)
        c.setFillColor(INK)
        c.setFont(SANS_B, 11.6)
        c.drawString(x + 0.34 * inch, yy - 0.02 * inch, head)
        para(c, body, x + 0.34 * inch, yy - 0.22 * inch, colw - 0.34 * inch, size=10.2, leading=13.2, color=MUTED)

    callout(
        c,
        "The rider does nothing new. The conductor does one thing. The operator gets a record that did not exist before.",
        BOTTOM + 0.18 * inch,
        height=0.56 * inch,
    )
    check(y - 4.30 * inch, "solution")


def capture(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Product", "From a conversation to a row you can act on.", 5)

    rows = [
        ["Rating", "2 / 5", "Route-level CSAT; alert threshold"],
        ["Issue", "\"AC not working\"", "Category trend; maintenance ticket"],
        ["Delay", "\"10-15 minutes\"", "On-time performance; refund policy"],
        ["Positive", "\"Clean washroom at the stop\"", "What to protect and repeat"],
        ["Callback", "Yes / No", "Service-recovery queue"],
        ["Verbatim", "\"Bus was fine, but the driver...\"", "Coaching; escalation"],
        ["Evidence", "Recording + transcript", "Dispute resolution; audit"],
    ]
    y = table(
        c,
        ["Field", "Example from a real call", "What the operator does with it"],
        rows,
        [1.50, 3.70, 4.40],
        y,
        size=10.4,
        pad=6.2,
        first_bold=True,
    )

    para(
        c,
        "Every row is attached to a trip, a stop, a conductor and a timestamp. That is the difference between "
        "a review and an operating record: two Tuesdays can be compared, and a complaint can be traced to the "
        "run that caused it.",
        M,
        y - 0.22 * inch,
        CW * 0.72,
        size=11.6,
        leading=15.2,
        color=MUTED,
    )

    callout(
        c,
        "The unit of feedback is the trip, not the customer. That is what makes it comparable.",
        BOTTOM + 0.20 * inch,
        height=0.52 * inch,
    )
    check(y - 0.90 * inch, "capture")


def built(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Product", "This already runs end to end.", 6)

    bullets(
        c,
        [
            "<b>Route -> bus trip -> passenger manifest.</b> SQLite by default; Turso optional. Seeded Pune-Mumbai trip on first run.",
            "<b>Conductor mobile view.</b> Voice arrival, voice alerts, voice notes, and a trip/conductor switcher for multiple active trips.",
            "<b>Outbound worker.</b> Real Bolna calls, retries, a kill switch, idempotent webhooks and a hard 5-minute cap.",
            "<b>Post-call record.</b> Rating, issue, transcript, recording, per-trip audit; undo keeps completed calls, cancels queued ones and requeues only unreached riders.",
            "<b>Indian numbers.</b> Accepted with or without +91, stored as E.164; seed numbers are blocked structurally before dialling.",
            "<b>Money on screen.</b> Bolna wallet as source of truth, rupees and minutes remaining, cumulative spend per call.",
            "<b>Runs without keys.</b> docker compose up gives the full app in mock mode; 125 API tests and a typed web build.",
        ],
        M,
        y,
        CW * 0.66,
        size=12.2,
        leading=15.6,
        gap=9,
    )

    bx = M + CW * 0.70
    bw = CW * 0.30
    c.setFillColor(SURFACE)
    c.roundRect(bx, y - 3.55 * inch, bw, 3.40 * inch, 6, stroke=0, fill=1)
    c.setFillColor(GREEN)
    c.setFont(SANS_B, 8.4)
    c.drawString(bx + 16, y - 0.28 * inch, "WHAT THE RIDER HEARS")
    lines = [
        "\"Namaste, Sahyadri Roadways se Priya. Aap Talegaon pe utre, right?\"",
        "\"Haan.\"",
        "\"Aaj ki bus 1 se 5 mein kitni thi?\"",
        "\"Do.\"",
        "\"Kya achha laga?\"",
        "\"AC, aur driver ne time pe chhoda.\"",
        "\"Kya ek cheez better ho sakti thi?\"",
        "\"Washroom stop pe saaf nahi tha.\"",
        "\"Samajh gayi. Main note kar rahi hoon. Dhanyavaad.\"",
    ]
    yy = y - 0.60 * inch
    for i, line in enumerate(lines):
        if i % 2 == 0:
            c.setFillColor(FOREST)
            c.setFont(SANS_B, 9.4)
        else:
            c.setFillColor(MUTED)
            c.setFont(SANS_I, 9.4)
        yy = para(c, line, bx + 16, yy, bw - 32, size=9.4, leading=12.0, font=SANS_B if i % 2 == 0 else SANS_I,
                  color=FOREST if i % 2 == 0 else MUTED) - 4

    callout(
        c,
        "The demo is the product. No fake calls in the recording: anyone can add a number and get a real one.",
        BOTTOM + 0.20 * inch,
        height=0.52 * inch,
    )
    check(y - 4.05 * inch, "built")


def why_now(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Why now", "Voice became cheaper than the ticket.", 7)

    y = stat_band(
        c,
        [
            ("Rs 5.52/min", "Bolna all-in, pay-as-you-go\n(Bolna list, Nov 2026)"),
            ("Rs 0.49/min", "Sarvam speech-to-text\n(Sarvam list, Nov 2026)"),
            ("Rs 2.00", "Sarvam TTS per 1,000 chars\n(v4 Flash, Nov 2026)"),
            ("Rs 5.21", "Measured wallet debit per\ncompleted 69-104s call"),
        ],
        y,
    )

    left = [
        "<b>The all-in cost of a real conversation is now a line item.</b> A 69-104 second completed call cost us "
        "Rs 4.60-6.42 in wallet debit; the average across three calls was Rs 5.21. A human calling attempt costs "
        "several times that, before the agent's time is counted.",
        "<b>The ticket is the benchmark, not the software budget.</b> The average intercity seat in Apr-Sep 2025 "
        "was Rs 943. A Rs 10 call is 1.1% of that seat, and about 0.3% of a Rs 2,900 Pune-Mumbai fare.",
        "<b>Reach does not depend on a smartphone.</b> The rider needs no app, no data plan and no literacy "
        "beyond speaking. A feature phone is enough.",
    ]
    bullets(c, left, M, y - 0.05 * inch, CW * 0.62, size=12.2, leading=15.8, gap=11)

    bx = M + CW * 0.665
    bw = CW * 0.335
    c.setFillColor(FOREST)
    c.roundRect(bx, y - 3.48 * inch, bw, 3.36 * inch, 8, stroke=0, fill=1)
    c.setFillColor(CREAM)
    c.setFont(SANS_B, 8.4)
    c.drawString(bx + 18, y - 0.30 * inch, "WAS THIS POSSIBLE TWO YEARS AGO?")
    para(
        c,
        "No. Indic speech recognition could not hold a code-mixed Hinglish conversation, outbound calling "
        "required a telephony team, and a per-minute agent cost more than the margin on the trip.",
        bx + 18,
        y - 0.62 * inch,
        bw - 36,
        size=12.0,
        leading=16.2,
        color=CREAM,
    )
    c.setStrokeColor(HexColor("#3C6B58"))
    c.line(bx + 18, y - 2.06 * inch, bx + bw - 18, y - 2.06 * inch)
    para(
        c,
        "The hard part is no longer the model. It is earning the conductor's trust on a moving bus and "
        "staying inside a regulated calling regime.",
        bx + 18,
        y - 2.24 * inch,
        bw - 36,
        size=10.6,
        leading=14.0,
        color=HexColor("#CFE0D5"),
    )

    callout(
        c,
        "Two years ago this was a call centre. Today it is a line item smaller than the printed ticket.",
        BOTTOM + 0.20 * inch,
        height=0.52 * inch,
    )
    check(y - 3.55 * inch, "why now")


def market_method(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Market", "Built from trips, not from a report cover.", 8)

    y = para(
        c,
        "The unit of value is one connected feedback call. We price it at Rs 10, assume a 65% answer rate "
        "(the conservative end of India's 55-70% voice answer range), and charge only when the call connects. "
        "That gives Rs 6.50 of revenue per rider attempted. TAM below is completed trips x 65% x Rs 10, with no "
        "penetration assumed.",
        M,
        y,
        CW * 0.67,
        size=11.4,
        leading=15.2,
        color=INK,
    )

    rows = [
        ["Intercity buses", "223.85M journeys (FY25)", "redBus BusTrack", "Rs 1,455 Cr", "Rs 728 Cr"],
        ["Branded hotels", "48.8M room-nights", "Hotelivate 2025", "Rs 317 Cr", "Rs 159 Cr"],
        ["Ride-hailing cabs", "591M trips (1.62M/day)", "Motilal Oswal, Jan 2025", "Rs 384 Cr", "Rs 192 Cr"],
        ["Domestic flights", "165.4M passengers (FY25)", "DGCA / ICRA", "Rs 1,075 Cr", "Rs 538 Cr"],
        ["Total", "", "", "Rs 3,231 Cr", "Rs 1,615 Cr"],
    ]
    y = table(
        c,
        ["Category", "Annual completed trips", "Source", "TAM at 65% x Rs 10", "Reachable at 50%"],
        rows,
        [1.70, 2.25, 2.10, 1.55, 1.55],
        y - 0.14 * inch,
        size=10.2,
        pad=6.6,
        first_bold=True,
        highlight_last=True,
    )

    notes = [
        "<b>Hotels:</b> 196,464 branded rooms x 68% occupancy x 365. Independent hotels are excluded, so this undercounts the market.",
        "<b>Cabs:</b> Uber 840k + Ola 460k + Rapido 320k cab trips/day. Bike taxis are excluded: a Rs 50-100 ticket cannot carry a Rs 10 call.",
        "<b>Flights:</b> 165.4M domestic passengers in FY25. At a Rs 6,000 fare, Rs 10 is 0.17%.",
        "<b>Reachability:</b> the 50% column is an assumption for consenting, valid-mobile, digitally manifest operators. It is not a forecast.",
    ]
    yy = y - 0.16 * inch
    for note in notes:
        c.setFillColor(GREEN)
        c.circle(M + 3, yy - 4, 2.2, stroke=0, fill=1)
        yy = para(c, note, M + 14, yy, CW * 0.94, size=8.8, leading=11.2, color=MUTED) - 3

    callout(
        c,
        "Rs 3,200 Cr is the ceiling if every completed trip in these four categories were called and 65% answered. We underwrite the beachhead, not the ceiling.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(yy, "market method")


def unit_economics(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Market", "450 buses is a business. The rest is expansion.", 9)

    # left: assumptions and per-bus math
    c.setFillColor(GREEN)
    c.setFont(SANS_B, 8.4)
    c.drawString(M, y, "ONE BUS, ONE MONTH")
    assumptions = [
        "40 seats, 60% occupancy, 1.5 intercity trips/day, 30 days",
        "= 1,080 riders a month",
        "65% answer = 702 connected calls",
        "Rs 10 per connected call; Rs 5.21 provider cost",
    ]
    yy = y - 0.22 * inch
    for a in assumptions:
        yy = para(c, "- " + a, M, yy, CW * 0.42, size=10.2, leading=13.0, color=MUTED) - 2

    rows = [
        ["Revenue", "702 x Rs 10", "Rs 7,020"],
        ["Provider cost", "702 x Rs 5.21", "Rs 3,657"],
        ["Gross profit", "48% margin", "Rs 3,363"],
        ["Annual per bus", "x 12", "Rs 84,240"],
        ["Annual GP per bus", "x 12", "Rs 40,356"],
    ]
    y2 = table(c, ["Per bus / month", "Math", "Amount"], rows, [1.65, 1.80, 1.35], yy - 0.12 * inch, size=9.8, pad=5.2, first_bold=True)

    # right: beachhead ladder
    bx = M + CW * 0.545
    bw = CW * 0.455
    c.setFillColor(FOREST)
    c.roundRect(bx, y - 3.55 * inch, bw, 3.50 * inch, 8, stroke=0, fill=1)
    c.setFillColor(CREAM)
    c.setFont(SANS_B, 8.4)
    c.drawString(bx + 18, y - 0.30 * inch, "BEACHHEAD: 15 OPERATORS x 30 BUSES")

    ladder = [
        ("450 buses", "Rs 3.79 Cr ARR", "Rs 1.82 Cr gross profit"),
        ("30% penetration in year 1", "Rs 1.14 Cr ARR", "Rs 55 L gross profit"),
        ("One route, 30 buses", "~21,000 calls/month", "one reference customer"),
    ]
    yy = y - 0.68 * inch
    for head, mid, tail in ladder:
        c.setFillColor(CREAM)
        c.setFont(SANS_B, 13.0)
        c.drawString(bx + 18, yy, head)
        c.setFillColor(HexColor("#CFE0D5"))
        c.setFont(SANS, 10.0)
        c.drawString(bx + 18, yy - 0.20 * inch, mid)
        c.setFillColor(HexColor("#8FB3A2"))
        c.setFont(SANS, 9.0)
        c.drawString(bx + 18, yy - 0.37 * inch, tail)
        c.setStrokeColor(HexColor("#3C6B58"))
        c.setLineWidth(0.5)
        c.line(bx + 18, yy - 0.50 * inch, bx + bw - 18, yy - 0.50 * inch)
        yy -= 0.74 * inch

    para(
        c,
        "The pilot is priced on connected calls, so the operator's downside is bounded by how many riders answer. "
        "Our downside is bounded by the 5-minute cap and the rupee budget.",
        bx + 18,
        yy + 0.06 * inch,
        bw - 36,
        size=9.4,
        leading=12.4,
        color=HexColor("#CFE0D5"),
    )

    callout(
        c,
        "One route, 30 buses, 21,000 calls a month is enough to prove the loop and fund the next route.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(min(y2, y - 3.62 * inch), "unit economics")


def deps_overview(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Dependencies", "The stack is rented. The workflow is ours.", 10)

    rows = [
        ["Orchestration + telephony", "Bolna, with Indian numbers via Plivo/Vobiz", "Fastest path to a real Indian call: tools, webhooks, retries", "Rs 5.52/min PAYG; Rs 5.21 measured/call", "WAPI / Vapi / Retell / Exotel behind the provider interface; mock mode is the default"],
        ["Speech-to-text", "Sarvam saaras:v4", "Code-mixed Hindi, Marathi, English", "Rs 0.49/min", "Deepgram nova-3 fallback; Type tab always available"],
        ["Text-to-speech", "Sarvam bulbul:v4-flash (Ishita, 1.2x)", "Natural Hinglish; per-language voices", "Rs 2.00 / 1,000 chars", "bulbul:v3 Priya; another TTS via config"],
        ["Post-call model", "DeepSeek V4 Flash", "Cheap structuring and summary of the transcript", "< Rs 0.10/call", "Deterministic extractor in the app; schema-first, so no data loss"],
        ["Data + hosting", "SQLite or Turso; Vercel; Cloudflare Tunnel", "Zero-key local run; cheap hosted path", "Free tier -> ~$20/mo", "docker compose, any Postgres, named tunnel"],
    ]
    y = table(
        c,
        ["Layer", "What we use", "Why", "List cost", "If it disappears"],
        rows,
        [1.55, 2.55, 2.55, 2.15, 3.15],
        y,
        size=8.7,
        header_size=8.2,
        pad=4.6,
        first_bold=True,
    )

    para(
        c,
        "The rider record, the conductor workflow and the per-trip data model are ours. Every rented layer sits "
        "behind an interface with a second option, so a price change or an outage is a migration, not an outage "
        "of the product.",
        M,
        y - 0.18 * inch,
        CW * 0.90,
        size=9.8,
        leading=12.8,
        color=MUTED,
    )

    callout(
        c,
        "No provider owns the rider record, the conductor workflow or the operator relationship. That is the part we keep.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(y - 0.75 * inch, "deps overview")


def dep_bolna(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Dependencies", "Bolna is the risk we can see.", 11)

    left = [
        "<b>What it does:</b> outbound dialling, agent runtime, STT/TTS/LLM orchestration, tool calls, webhooks, retries and concurrency. One agent spec lives in the repo.",
        "<b>Cost:</b> Rs 5.52/min pay-as-you-go (6 cents); Rs 4.15-4.60/min at larger top-ups; Pilot Rs 3.83-4.25/min; enterprise from Rs 1.50/min. Indian numbers $5/month via Plivo or Vobiz, after KYC.",
        "<b>Measured:</b> three completed calls of 69-104 seconds debited Rs 4.60-6.42, average Rs 5.21. Budget from the wallet, not the rate card.",
    ]
    bullets(c, left, M, y, CW * 0.57, size=11.0, leading=14.4, gap=8)

    risks = [
        ("Prepaid wallet", "Calls stop when credits run out. We show rupees and minutes left, and alert early."),
        ("Concurrency", "Plan-bound, up to 25 on Pilot and lower on PAYG. A 30-bus route queues; we batch."),
        ("KYC + numbers", "Numbers need KYC; regulated series need DLT. Approval is a lead-time item."),
        ("Single vendor", "A price change or outage hits every call. The interface and mock mode keep us portable."),
    ]
    bx = M + CW * 0.60
    bw = CW * 0.40
    c.setFillColor(SURFACE)
    c.roundRect(bx, y - 3.55 * inch, bw, 3.48 * inch, 6, stroke=0, fill=1)
    c.setFillColor(RED)
    c.setFont(SANS_B, 8.2)
    c.drawString(bx + 16, y - 0.26 * inch, "AVAILABILITY RISK")
    yy = y - 0.60 * inch
    for head, body in risks:
        c.setFillColor(INK)
        c.setFont(SANS_B, 9.6)
        c.drawString(bx + 16, yy, head)
        yy = para(c, body, bx + 16, yy - 0.17 * inch, bw - 32, size=8.8, leading=11.4, color=MUTED) - 13

    para(
        c,
        "Mitigation: the worker is an interface (WORKER_PROVIDER=mock|bolna); the agent spec, prompt and tools are versioned; "
        "webhooks are idempotent; a kill switch and a 5-minute cap bound the blast radius. A second vendor is a config change, not a rewrite.",
        M,
        y - 3.72 * inch,
        CW * 0.94,
        size=9.4,
        leading=12.4,
        color=FOREST,
    )

    callout(
        c,
        "The risk is not that Bolna fails. It is that we build something only Bolna can run. We have not.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(y - 4.15 * inch, "dep bolna")


def dep_speech(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Dependencies", "Speech is the product. It is also the most fragile part.", 12)

    rows = [
        ["Sarvam STT", "saaras:v4, hi + code-mixed", "Rs 0.49/min PAYG\nRs 0.38 Business", "Rate limits by plan; model churn; dialect quality", "Deepgram nova-3 fallback; editable transcript"],
        ["Sarvam TTS", "bulbul:v4-flash\nIshita code-mixed, 1.2x", "Rs 2.00 / 1k chars\nv3: Rs 3.00", "Voice/timbre taste; per-language gaps", "v3 Priya for mr/en; voice is config"],
        ["Deepgram", "nova-3, Hindi fallback", "$0.0048/min promo\n(list $0.0077)", "Promo has no stated end date; weaker code-mixing", "Fallback only; transcript is reviewable"],
        ["DeepSeek", "V4 Flash, post-call structuring", "$0.30 input /\n$1.20 output per 1M", "Model IDs retire; peak pricing; data leaves India", "Pin model; redact; deterministic extractor"],
    ]
    y = table(
        c,
        ["Provider", "Model / role", "Cost", "Main risk", "Mitigation"],
        rows,
        [1.35, 2.55, 1.85, 3.15, 3.10],
        y,
        size=8.8,
        pad=5.0,
        first_bold=True,
    )

    notes = [
        "<b>Deepgram arithmetic:</b> $0.0048/min is about Rs 0.44/min at Rs 92; the list rate of $0.0077 is about Rs 0.71/min. The discount is labelled a promotion with no end date, so we budget the list rate.",
        "<b>DeepSeek arithmetic:</b> a 2,000-token webhook plus a 300-token answer costs about $0.001, or Rs 0.09. It is not in the call path; if it fails, the rating and issue are still extracted and only the summary is lost.",
        "<b>Today:</b> the live agent runs Bolna's bundled conversation model. DeepSeek is the drop-in for post-call structuring and is what we price here; the extraction schema is already deterministic.",
    ]
    yy = y - 0.14 * inch
    for note in notes:
        c.setFillColor(GREEN)
        c.circle(M + 3, yy - 4, 2.2, stroke=0, fill=1)
        yy = para(c, note, M + 14, yy, CW * 0.95, size=8.7, leading=11.0, color=MUTED) - 3

    callout(
        c,
        "The LLM is not in the call path. A model outage costs a summary, not the call or the record.",
        BOTTOM + 0.18 * inch,
        height=0.50 * inch,
    )
    check(yy, "dep speech")


def regulation(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Dependencies", "The licence to call is not the API key.", 13)

    left = [
        "<b>TRAI TCCCPR 2018, amended in 2025 and September 2026.</b> Commercial communication must use registered headers or number series. Every sender must declare A2P calls to the originating access provider in advance, and the declaration is recorded on the DLT platform.",
        "<b>The series are not interchangeable.</b> 140xx is for promotional calls; 1600xx is for BFSI and government service calls; 1601xx is being extended in phases to other sectors. Phase II (27 Nov 2026) names travel agencies, commercial airlines and ride-hailing aggregators, but only entities with turnover of Rs 500 crore or more.",
        "<b>Our reading: a feedback call on a completed booking is a service follow-up, not marketing.</b> It still needs a relationship and an A2P declaration. We will get that classification confirmed in writing before scale; the moment the script becomes promotional, it is a different category with a different consent bar.",
        "<b>DPDP Act 2023</b> adds notice, purpose limitation and retention duties on top of the telecom rules.",
    ]
    bullets(c, left, M, y, CW * 0.58, size=10.8, leading=14.0, gap=7)

    bx = M + CW * 0.615
    bw = CW * 0.385
    c.setFillColor(FOREST)
    c.roundRect(bx, y - 3.65 * inch, bw, 3.55 * inch, 8, stroke=0, fill=1)
    c.setFillColor(CREAM)
    c.setFont(SANS_B, 8.4)
    c.drawString(bx + 18, y - 0.28 * inch, "HOW THE PRODUCT RESPONDS")
    items = [
        "The operator is the Sender of record; BusFeed is the processor.",
        "Booking creates the relationship. No consent checkbox; an explicit opt-out is permanent.",
        "No offers, no promotions, no cross-sell in the call.",
        "Caller ID is the operator's number, not an unknown mobile.",
        "9am-9pm calling window; one retry; cap per rider per month.",
        "Transcripts retained 90 days; numbers masked in the UI; audio access is audited.",
    ]
    yy = y - 0.64 * inch
    for item in items:
        c.setFillColor(GREEN)
        c.circle(bx + 21, yy - 4, 2.0, stroke=0, fill=1)
        yy = para(c, item, bx + 31, yy, bw - 50, size=9.6, leading=12.4, color=CREAM) - 5

    callout(
        c,
        "This is why we sell to operators, not around them: the regulated relationship already exists. We make it useful.",
        BOTTOM + 0.18 * inch,
        height=0.56 * inch,
    )
    check(min(y - 4.15 * inch, yy), "regulation")


def gtm(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Go to market", "Buses first. One route at a time.", 14)

    left = [
        "<b>Why buses:</b> 6,073 private operators and 65,000-70,000 intercity buses. Most operators run 2-10 buses, so the owner answers the phone.",
        "<b>The economics work at the ticket level:</b> the average seat is Rs 943. A Rs 10 call is 1.1% of it, and the operator already spends more on a missed-stop complaint.",
        "<b>The trigger is unique:</b> a conductor marks a stop, and the manifest says exactly who is getting off. No other vertical hands us the moment, the person and the phone number together.",
        "<b>The pain is measurable:</b> missed stops, repeat calls, refunds and public reviews. We can show a before-and-after on one route.",
        "<b>Channels:</b> operator associations, bus body builders, redBus/Abhibus operator teams, and one route-level reference that does the selling.",
    ]
    bullets(c, left, M, y, CW * 0.55, size=10.9, leading=14.2, gap=8)

    bx = M + CW * 0.585
    bw = CW * 0.415
    c.setFillColor(SURFACE)
    c.roundRect(bx, y - 3.86 * inch, bw, 3.80 * inch, 6, stroke=0, fill=1)
    c.setFillColor(GREEN)
    c.setFont(SANS_B, 8.3)
    c.drawString(bx + 16, y - 0.26 * inch, "THE WEDGE AND THE FIRST 90 DAYS")
    plan = [
        ("Wedge", "Pune-Mumbai, 1 operator, 20-30 buses. Two weeks free, then a paid pilot."),
        ("Buyer", "Owner or ops head, not IT. Pitch a complaint number, not a dashboard."),
        ("Weeks 1-2", "3 operators; install the conductor flow; baseline complaints."),
        ("Weeks 3-6", "1 route live; 35% connected; 90% of low ratings followed up in 24h."),
        ("Weeks 7-12", "Price test Rs 8/10/12; one case study; 10 paid routes."),
    ]
    yy = y - 0.60 * inch
    for head, body in plan:
        c.setFillColor(FOREST)
        c.setFont(SANS_B, 8.8)
        c.drawString(bx + 16, yy, head)
        yy = para(c, body, bx + 16, yy - 0.16 * inch, bw - 32, size=8.7, leading=11.2, color=MUTED) - 20

    callout(
        c,
        "We are not selling a dashboard. We are selling the 40 calls that would have become complaints.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(min(y - 3.60 * inch, yy), "gtm")


def expansion(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Go to market", "Same loop, bigger tickets.", 15)

    rows = [
        ["1. Buses\n(0-12 months)", "Stop reached", "Rs 943-3,000", "Volume; hardest trigger; fragmented owners", "Owner-direct, route by route"],
        ["2. Hotels\n(12-24 months)", "Checkout", "Rs 2,000-6,500/night", "1.96 lakh branded rooms; ~50% of new supply is mid-market", "Chain ops/GM; PMS integration"],
        ["3. Flights\n(24-36 months)", "Landing", "Rs 6,000", "165M domestic passengers; CX budgets", "Airline CX or BPO partner"],
        ["4. Ride-hailing\n(later)", "Trip end", "Rs 50-500", "Highest frequency; lowest ticket; needs a cheaper call", "Platform partnership"],
    ]
    y = table(
        c,
        ["Phase", "Trigger", "Ticket", "Why it works", "Sales motion"],
        rows,
        [2.20, 1.30, 1.60, 4.20, 2.70],
        y,
        size=9.4,
        pad=6.0,
        first_bold=True,
    )

    para(
        c,
        "Surface area = trips x ticket value x willingness to pay. Buses give volume and a trigger. Hotels give value "
        "and chain-wide distribution. Flights give enterprise scale. The product does not change between them; the "
        "trigger, the buyer and the integration do.",
        M,
        y - 0.18 * inch,
        CW * 0.72,
        size=11.0,
        leading=14.6,
        color=INK,
    )

    para(
        c,
        "Order matters. A hotel chain will not buy a vendor with no reference account, and an airline will not buy "
        "a vendor with no hotel chain. Each phase is the reference for the next.",
        M,
        y - 1.25 * inch,
        CW * 0.72,
        size=9.8,
        leading=13.0,
        color=MUTED,
    )

    callout(
        c,
        "The product does not change. The trigger and the buyer change. We do not skip a step.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(y - 1.55 * inch, "expansion")


def risks(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Risk", "What could go wrong, and what we do about it.", 16)

    rows = [
        ["Answer rate below 35%", "Connected / attempted, by route", "Operator caller ID, 8-minute timing, one retry, WhatsApp fallback, frequency cap"],
        ["Spam labelling or TRAI action", "Delivery failures, complaints", "Operator as sender, DLT declaration, service-only script, permanent opt-out, 9-9 window"],
        ["Conductor will not speak", "Share of stops marked by voice", "One button, tap fallback, 30-second training, supervisor view"],
        ["Language quality", "Correction rate on transcripts", "Sarvam + human review, Type tab, per-language voice, stop-name glossary"],
        ["Unit cost drift", "Cost per connected call vs Rs 5.21", "5-minute cap, rupee budget, kill switch, vendor arbitrage"],
        ["Privacy incident", "Audit, access logs", "Masked numbers, 90-day audio, redaction before LLM, DPDP review"],
        ["Single vendor outage", "Failed dial attempts", "Provider interface, mock mode, second vendor, queued retry"],
    ]
    y = table(
        c,
        ["Risk", "Early signal", "Response"],
        rows,
        [2.80, 3.30, 5.90],
        y,
        size=9.4,
        pad=5.2,
        first_bold=True,
    )

    callout(
        c,
        "The two that kill this are spam labelling and conductor non-adoption. Both are product problems, not AI problems.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(y - 0.10 * inch, "risks")


def positioning(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Positioning", "Not a survey tool. Not a call centre.", 17)

    rows = [
        ["Survey platforms", "SurveyMonkey, Qualtrics, Typeform", "Ask later, by link or email; report the score", "No trigger, no call, no operational record; median CSAT response 7.5%"],
        ["Contact-centre software", "Exotel, Ozonetel, Knowlarity", "Dialler, IVR and human agents", "No trip context, no conductor workflow, per-agent cost"],
        ["Voice-agent infrastructure", "Bolna, Vapi, Retell", "Build a voice agent", "Horizontal; we own the vertical loop, data model and operator relationship"],
        ["Review platforms", "Google, TripAdvisor", "Public, late, unlinked", "After the fact, not comparable to a trip"],
    ]
    y = table(
        c,
        ["Category", "Examples", "What they do", "Why this is different"],
        rows,
        [2.00, 2.80, 3.20, 4.00],
        y,
        size=9.6,
        pad=7.0,
        first_bold=True,
    )

    para(
        c,
        "The defensible asset is not the model or the phone line. It is the trip-level record: who was on the bus, "
        "which stop they reached, what they said, and what the operator changed. That record compounds with every "
        "route and is not available to a horizontal platform.",
        M,
        y - 0.22 * inch,
        CW * 0.78,
        size=11.2,
        leading=15.0,
        color=INK,
    )

    callout(
        c,
        "Bolna can be swapped. The operator relationship and the trip record cannot.",
        BOTTOM + 0.18 * inch,
        height=0.52 * inch,
    )
    check(y - 0.95 * inch, "positioning")


def ask(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Team and ask", "One operator paying for one route.", 18)

    left = [
        "<b>Team:</b> Nachiket Kandari, solo founder - product and engineering. Built the API, worker, conductor view, ops view, agent and deployment.",
        "<b>What is already true:</b> live calls from a real agent, a real recording and transcript, a rupee budget, a 5-minute cap, Indian-number handling and 125 API tests.",
        "<b>90-day milestone:</b> 3 paying operators, 10 routes, 10,000 connected calls and one published case study covering missed-stop rate, connect rate and CSAT.",
        "<b>What we will not do:</b> a rider app, demand aggregation, a consumer brand or our own telephony stack.",
    ]
    bullets(c, left, M, y, CW * 0.60, size=11.6, leading=15.2, gap=10)

    bx = M + CW * 0.635
    bw = CW * 0.365
    c.setFillColor(FOREST)
    c.roundRect(bx, y - 3.60 * inch, bw, 3.50 * inch, 8, stroke=0, fill=1)
    c.setFillColor(CREAM)
    c.setFont(SANS_B, 8.4)
    c.drawString(bx + 18, y - 0.28 * inch, "THE ASK")
    para(
        c,
        "Intros to intercity operators in Maharashtra and Karnataka with 20-100 buses. One mid-market hotel "
        "chain for the phase-2 pilot. A conversation with an airline CX lead is a bonus, not a priority.",
        bx + 18,
        y - 0.62 * inch,
        bw - 36,
        size=13.0,
        leading=17.6,
        color=CREAM,
    )
    c.setStrokeColor(HexColor("#3C6B58"))
    c.line(bx + 18, y - 2.18 * inch, bx + bw - 18, y - 2.18 * inch)
    para(
        c,
        "Round 3 is not a new feature. It is one operator renewing after the pilot. If that happens, the "
        "hotel and flight expansions are a sales problem, not a product bet.",
        bx + 18,
        y - 2.36 * inch,
        bw - 36,
        size=10.8,
        leading=14.2,
        color=HexColor("#CFE0D5"),
    )

    callout(
        c,
        "The milestone is not a new feature. It is one operator paying for a route that works.",
        BOTTOM + 0.18 * inch,
        height=0.56 * inch,
    )
    check(y - 3.70 * inch, "ask")


def sources(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Appendix", "Sources, dates and what is an assumption.", 19)

    left = [
        "<b>Market</b>",
        "redBus India BusTrack, Apr-Sep 2025: 140.15M passengers, Rs 13,216 Cr GTV, 6,073 operators, Rs 943 average seat.",
        "redBus FY25: 223.85M intercity journeys.",
        "VIDEC, June 2025: 65,000-70,000 intercity buses; $5.7B market FY24; 8% CAGR to FY27.",
        "Hotelivate 2025: 2,008 hotels, 196,464 branded rooms.",
        "Horwath HTL 2025: 204k chain rooms; 27.7% midscale-economy.",
        "Motilal Oswal, Jan 2025: Uber 840k, Ola 460k, Rapido 320k cab trips/day.",
        "DGCA / ICRA: 165.4M domestic passengers FY25.",
        "Survicate 2025: 7.5% median CSAT response.",
        "ClearTouch airline case: 30% voice vs 5-10% SMS link.",
    ]
    right = [
        "<b>Costs</b>",
        "Bolna pricing page, Nov 2026: Rs 5.52/min PAYG; Pilot Rs 3.83-4.25/min; enterprise from Rs 1.50/min.",
        "Sarvam pricing, Nov 2026: STT Rs 0.49/min; TTS Rs 2.00/1k chars (v4 Flash), Rs 3.00 (v3).",
        "Deepgram pricing, Nov 2026: nova-3 streaming $0.0048/min promo; list $0.0077/min.",
        "DeepSeek pricing, Nov 2026: V4 Flash $0.30 input / $1.20 output per 1M at peak.",
        "Measured: 3 completed Bolna calls, 69-104s, wallet debit 5.0-6.98 cents.",
        "TRAI TCCCPR 2018; Third Amendment 2026; PIB release on 1601 series, 27 Nov 2026.",
        "<b>Assumptions (ours, not facts)</b>",
        "65% answer rate; Rs 10 per connected call; 50% reachable; 40 seats, 60% occupancy, 1.5 trips/day; 68% hotel occupancy.",
        "If a number is an assumption, it is labelled. The arithmetic is reproducible from the cells on the page.",
    ]
    yy = y
    for item in left:
        if item.startswith("<b>"):
            yy -= 0.20 * inch
            c.setFillColor(GREEN)
            c.setFont(SANS_B, 8.8)
            c.drawString(M, yy, item.replace("<b>", "").replace("</b>", "").upper())
            yy -= 0.26 * inch
        else:
            c.setFillColor(GREEN)
            c.circle(M + 3, yy - 4, 1.8, stroke=0, fill=1)
            yy = para(c, item, M + 12, yy, CW * 0.45, size=9.0, leading=11.4, color=MUTED) - 4
    yy2 = y
    rx = M + CW * 0.515
    for item in right:
        if item.startswith("<b>"):
            yy2 -= 0.20 * inch
            c.setFillColor(GREEN)
            c.setFont(SANS_B, 8.8)
            c.drawString(rx, yy2, item.replace("<b>", "").replace("</b>", "").upper())
            yy2 -= 0.26 * inch
        else:
            c.setFillColor(GREEN)
            c.circle(rx + 3, yy2 - 4, 1.8, stroke=0, fill=1)
            yy2 = para(c, item, rx + 12, yy2, CW * 0.47, size=9.0, leading=11.4, color=MUTED) - 4

    c.setFillColor(MUTED)
    c.setFont(SANS, 7.4)
    c.drawString(M, 0.34 * inch, "All links and source documents are in docs/build-for-bharat/DECK_SOURCES.md in the public repo.")
    check(min(yy, yy2), "sources")


def build() -> None:
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("BusFeed - Build for Bharat Round 2")
    c.setAuthor("Nachiket Kandari")
    c.setSubject("Problem, solution, market, dependencies and go-to-market")

    title_slide(c)
    c.showPage()
    problem(c)
    c.showPage()
    insight(c)
    c.showPage()
    solution(c)
    c.showPage()
    capture(c)
    c.showPage()
    built(c)
    c.showPage()
    why_now(c)
    c.showPage()
    market_method(c)
    c.showPage()
    unit_economics(c)
    c.showPage()
    deps_overview(c)
    c.showPage()
    dep_bolna(c)
    c.showPage()
    dep_speech(c)
    c.showPage()
    regulation(c)
    c.showPage()
    gtm(c)
    c.showPage()
    expansion(c)
    c.showPage()
    risks(c)
    c.showPage()
    positioning(c)
    c.showPage()
    ask(c)
    c.showPage()
    sources(c)
    c.showPage()
    c.save()

    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.1f} KB)")
    for w in WARNINGS:
        print("WARN", w)


if __name__ == "__main__":
    build()
