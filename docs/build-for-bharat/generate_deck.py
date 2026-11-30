"""Render the Build for Bharat Round 2 deck to PDF.

Usage:
    python docs/build-for-bharat/generate_deck.py

Requires reportlab (see docs/requirements-deck.txt). Writes
BusFeed_BuildForBharat_Deck.pdf beside this script.

The copy mirrors DECK.md. Standard PDF fonts are used, so the text stays
selectable and the file stays small. Devanagari is transliterated for that
reason; the app and the video carry the real script.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import inch
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

OUT = Path(__file__).with_name("BusFeed_BuildForBharat_Deck.pdf")
IMG_DIR = Path(__file__).with_name("img")
W, H = 13.333 * inch, 7.5 * inch
M = 0.62 * inch
CONTENT_W = W - 2 * M

CREAM = HexColor("#F4F0E7")
SURFACE = HexColor("#FFFDF8")
INK = HexColor("#17251E")
MUTED = HexColor("#6F7B73")
FOREST = HexColor("#0D3529")
FOREST_2 = HexColor("#164D3B")
LINE = HexColor("#DCD3C3")
AMBER = HexColor("#D9772C")
RED = HexColor("#B44A34")
GREEN = HexColor("#2B7A5B")

SERIF_BOLD = "Times-Bold"
SANS = "Helvetica"
SANS_BOLD = "Helvetica-Bold"


def clean(text: str) -> str:
    return (
        text.replace("\u20b9", "Rs ")
        .replace("\u2248", "~")
        .replace("\u2192", "->")
        .replace("\u2264", "<=")
        .replace("\u2011", "-")
    )


def wrap(text: str, font: str, size: float, width: float) -> list[str]:
    words = clean(text).split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if stringWidth(candidate, font, size) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def text_width(text: str, font: str, size: float) -> float:
    return stringWidth(clean(text), font, size)


def background(c: canvas.Canvas, color=CREAM) -> None:
    c.setFillColor(color)
    c.rect(0, 0, W, H, stroke=0, fill=1)


def header(c: canvas.Canvas, kicker: str, title: str, number: int) -> float:
    c.setFillColor(FOREST)
    c.setFont(SANS_BOLD, 9)
    c.drawString(M, H - 0.62 * inch, clean(kicker.upper()))
    c.setFillColor(MUTED)
    c.setFont(SANS, 9)
    c.drawRightString(W - M, H - 0.62 * inch, f"{number:02d}")

    c.setFillColor(INK)
    c.setFont(SERIF_BOLD, 33)
    y = H - 1.22 * inch
    for line in wrap(title, SERIF_BOLD, 33, CONTENT_W):
        c.drawString(M, y, line)
        y -= 0.46 * inch
    c.setStrokeColor(LINE)
    c.setLineWidth(1)
    c.line(M, y + 0.12 * inch, W - M, y + 0.12 * inch)
    return y - 0.08 * inch


def bullets(
    c: canvas.Canvas,
    items: list[str],
    x: float,
    y: float,
    width: float,
    size: float = 15,
    leading: float = 25,
    gap: float = 14,
    bullet_color=GREEN,
) -> float:
    for item in items:
        c.setFillColor(bullet_color)
        c.circle(x + 3.2, y - size * 0.33, 2.6, stroke=0, fill=1)
        c.setFillColor(INK)
        c.setFont(SANS, size)
        lines = wrap(item, SANS, size, width - 20)
        for i, line in enumerate(lines):
            c.drawString(x + 16, y - i * leading, line)
        y -= leading * len(lines) + gap
    return y


def paragraph(
    c: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    width: float,
    size: float = 13.5,
    leading: float = 20,
    color=INK,
    font=SANS,
) -> float:
    c.setFillColor(color)
    c.setFont(font, size)
    for line in wrap(text, font, size, width):
        c.drawString(x, y, line)
        y -= leading
    return y


def callout(c: canvas.Canvas, text: str, x: float, y: float, width: float, size: float = 12) -> float:
    lines = wrap(text, SANS_BOLD, size, width - 28)
    height = 16 + len(lines) * (size + 5)
    c.setFillColor(SURFACE)
    c.setStrokeColor(LINE)
    c.roundRect(x, y - height, width, height, 6, stroke=1, fill=1)
    c.setFillColor(FOREST)
    c.setFont(SANS_BOLD, size)
    ty = y - 10 - size
    for line in lines:
        c.drawString(x + 14, ty, line)
        ty -= size + 5
    return y - height


def table(
    c: canvas.Canvas,
    headers: list[str],
    rows: list[list[str]],
    x: float,
    y: float,
    width: float,
    col_fracs: list[float],
    size: float = 9.5,
    header_size: float = 9.0,
    row_pad: float = 7,
) -> float:
    cols = [width * f for f in col_fracs]
    c.setFont(SANS_BOLD, header_size)
    c.setFillColor(FOREST)
    c.drawString(x + 6, y - 12, clean(headers[0]))
    cx = x
    for i, head in enumerate(headers):
        if i:
            c.drawString(cx + 6, y - 12, clean(head))
        cx += cols[i]
    y -= 22
    c.setStrokeColor(FOREST)
    c.setLineWidth(1.2)
    c.line(x, y + 6, x + width, y + 6)

    for r, row in enumerate(rows):
        heights = []
        for i, cell in enumerate(row):
            lines = wrap(cell, SANS, size, cols[i] - 12)
            heights.append(len(lines))
        row_h = max(heights) * (size + 4) + row_pad
        if r % 2 == 1:
            c.setFillColor(SURFACE)
            c.rect(x, y - row_h, width, row_h, stroke=0, fill=1)
        cx = x
        c.setFont(SANS, size)
        max_lines = max(heights)
        for i, cell in enumerate(row):
            c.setFillColor(INK if i == 0 else MUTED)
            if i == 0:
                c.setFont(SANS_BOLD, size)
            else:
                c.setFont(SANS, size)
            lines = wrap(cell, SANS_BOLD if i == 0 else SANS, size, cols[i] - 12)
            ty = y - row_pad - size
            for line in lines:
                c.drawString(cx + 6, ty, line)
                ty -= size + 4
            cx += cols[i]
        y -= row_h
        c.setStrokeColor(LINE)
        c.setLineWidth(0.7)
        c.line(x, y, x + width, y)
    return y


def card(c: canvas.Canvas, x: float, y: float, w: float, h: float, fill=SURFACE, stroke=LINE) -> None:
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.roundRect(x, y - h, w, h, 8, stroke=1, fill=1)


def card_text(
    c: canvas.Canvas,
    x: float,
    y: float,
    w: float,
    title: str,
    body: list[str],
    accent=GREEN,
    title_size: float = 15,
    body_size: float = 10.5,
) -> None:
    c.setFillColor(accent)
    c.rect(x + 14, y - 30, 26, 3, stroke=0, fill=1)
    c.setFillColor(INK)
    c.setFont(SANS_BOLD, title_size)
    c.drawString(x + 14, y - 24, clean(title))
    ty = y - 24 - title_size - 8
    c.setFont(SANS, body_size)
    for line in body:
        c.setFillColor(MUTED)
        for wrapped in wrap(line, SANS, body_size, w - 28):
            c.drawString(x + 14, ty, wrapped)
            ty -= body_size + 4
        ty -= 3


# --------------------------------------------------------------------------

def slide_title(c: canvas.Canvas) -> None:
    background(c, FOREST)
    c.setFillColor(FOREST_2)
    c.circle(W - 0.9 * inch, H - 0.4 * inch, 2.6 * inch, stroke=0, fill=1)
    c.setFillColor(CREAM)
    c.setFont(SANS_BOLD, 10)
    c.drawString(M, H - 1.0 * inch, "BUILD FOR BHARAT  ·  ROUND 2")

    c.setFont(SERIF_BOLD, 74)
    c.drawString(M, H - 2.35 * inch, "BusFeed")
    c.setFillColor(HexColor("#CFE0D6"))
    c.setFont(SANS, 26)
    c.drawString(M, H - 2.95 * inch, "Voice-first operations for Indian bus travel.")

    c.setStrokeColor(HexColor("#3B6B57"))
    c.setLineWidth(1)
    c.line(M, H - 3.45 * inch, W - M, H - 3.45 * inch)

    c.setFillColor(HexColor("#DCE8E0"))
    c.setFont(SANS, 12.5)
    c.drawString(M, H - 3.85 * inch, "One tap from the conductor. Every rider gets a call in their own language.")
    c.drawString(M, H - 4.13 * inch, "Ops sees the trip, the call and the audit trail.")

    c.setFillColor(HexColor("#9FBDB0"))
    c.setFont(SANS, 11)
    c.drawString(M, 1.25 * inch, "Public infrastructure and civic services")
    c.drawString(M, 0.98 * inch, "Nachiket Kanadari  ·  solo  ·  November 2026")


def slide_problem(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "The problem", "Ten riders. Nine stops. One voice in the aisle.", 2)
    y = paragraph(
        c,
        "A bus leaves Pune for Mumbai. Nobody on board has a shared, reliable picture of who gets off where.",
        M,
        y - 0.05 * inch,
        CONTENT_W * 0.78,
        15.5,
        24,
        MUTED,
    )
    y -= 0.22 * inch
    bullets(
        c,
        [
            "The conductor coordinates by shouting. Destinations live in his head, on paper, or in a WhatsApp thread.",
            "The rider has no signal that their stop is next. They miss it, or stand up two stops early.",
            "Ops finds out after the complaint. There is no record of which stop was called, who was told, or what the rider said.",
            "The operator pays twice: a refund or a review, and a rider who books somewhere else next time.",
        ],
        M,
        y,
        CONTENT_W * 0.82,
        15.5,
        26,
        16,
    )
    callout(
        c,
        "This is an everyday coordination failure, not a market statistic.",
        M,
        1.15 * inch,
        CONTENT_W * 0.62,
    )


def slide_users(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Who we build for", "Four people, one bus, no app install.", 3)
    y = table(
        c,
        ["Person", "What they do today", "What they need"],
        [
            [
                "Conductor",
                "Shouts stop names, checks a paper list, answers the same question ten times.",
                "To record what happened in seconds, hands free, in the aisle.",
            ],
            [
                "Ops controller",
                "Phones riders, chases complaints, reconstructs the trip afterwards.",
                "One screen with the trip, the calls and the exceptions.",
            ],
            [
                "Rider",
                "Guesses, asks a neighbour, fills a form nobody reads.",
                "A phone call in their language at the right moment.",
            ],
            [
                "Owner",
                "Sees complaints, not operations. Hears about problems last.",
                "A number that goes down: missed stops, repeat calls, refunds.",
            ],
        ],
        M,
        y - 0.05 * inch,
        CONTENT_W,
        [0.16, 0.44, 0.40],
        13,
        9.5,
        24,
    )
    callout(
        c,
        "The conductor speaks. The rider answers. Neither installs anything.",
        M,
        y - 0.3 * inch,
        CONTENT_W * 0.7,
        12,
    )


def slide_loop(c: canvas.Canvas) -> None:
    background(c)
    header(c, "The solution", "One loop, end to end.", 4)
    steps = [
        ("1", "Mark the stop", "One tap on the next stop card. Alerts and notes are spoken."),
        ("2", "Calls are queued", "Every rider whose destination is that stop gets a call job."),
        ("3", "Rider answers", "A normal phone call in Hindi, Marathi or Hinglish. No app, no smartphone needed."),
        ("4", "Ops sees it", "The call, the rating, the issue, and a written audit trail."),
    ]
    w = (CONTENT_W - 3 * 0.18 * inch) / 4
    x = M
    top = H - 2.35 * inch
    for number, title, body in steps:
        card(c, x, top, w, 1.8 * inch)
        c.setFillColor(FOREST)
        c.setFont(SANS_BOLD, 11)
        c.drawString(x + 14, top - 26, number)
        c.setFillColor(INK)
        c.setFont(SANS_BOLD, 13.5)
        c.drawString(x + 14, top - 52, clean(title))
        ty = top - 80
        c.setFont(SANS, 11.5)
        for line in wrap(body, SANS, 11.5, w - 28):
            c.setFillColor(MUTED)
            c.drawString(x + 14, ty, line)
            ty -= 15.5
        x += w + 0.18 * inch
    paragraph(
        c,
        "That is the whole product. Everything else is the operator's back office.",
        M,
        2.55 * inch,
        CONTENT_W,
        13,
        18,
        MUTED,
    )


def slide_voice(c: canvas.Canvas) -> None:
    background(c)
    header(c, "Voice-first", "What is spoken, and what is still tapped.", 5)
    col_w = (CONTENT_W - 0.5 * inch) / 2
    top = H - 2.3 * inch
    card(c, M, top, col_w, 2.35 * inch)
    c.setFillColor(GREEN)
    c.setFont(SANS_BOLD, 11)
    c.drawString(M + 14, top - 24, "SPOKEN")
    bullets(
        c,
        [
            "Alerts: \"AC kaam nahi kar rahi\"",
            "Exception notes: \"seat 12 geela hai\"",
            "The entire rider conversation",
            "Free text, in four languages",
        ],
        M + 14,
        top - 52,
        col_w - 28,
        13,
        22,
        10,
    )

    x2 = M + col_w + 0.5 * inch
    card(c, x2, top, col_w, 2.35 * inch)
    c.setFillColor(AMBER)
    c.setFont(SANS_BOLD, 11)
    c.drawString(x2 + 14, top - 24, "STILL TAPPED")
    bullets(
        c,
        [
            "Choosing a trip",
            "Marking a stop reached",
            "Correcting a mistake",
            "Confirming when the machine is unsure",
        ],
        x2 + 14,
        top - 52,
        col_w - 28,
        13,
        22,
        10,
        bullet_color=AMBER,
    )
    paragraph(
        c,
        "A conductor on a moving bus gets one hand and no screen attention. Voice where he is moving; touch where he is deciding.",
        M,
        2.05 * inch,
        CONTENT_W * 0.8,
        13,
        18,
        MUTED,
    )


def slide_built(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Prototype", "What works today.", 6)
    left = [
        "Route -> bus trip -> passenger manifest, on SQLite or Turso",
        "Scheduling, trip status, rider add, call now, undo last arrival",
        "Conductor view with voice alerts and voice notes",
        "Alerts and notes in Hindi, Marathi, Kannada or English",
    ]
    right = [
        "Call worker with one retry and a kill switch",
        "Post-call feedback, issues, alerts, per-trip audit log",
        "Call recording and transcript on the same page",
        "Sarvam STT with a Deepgram Hindi fallback",
        "docker compose up, no keys, seeded Pune -> Mumbai trip",
        "125 API tests, typed web build, CI",
        "Explicit opt-out respected before every dial",
    ]
    top = y - 0.05 * inch
    bullets(c, left, M, top, CONTENT_W * 0.46, 14.5, 24, 15)
    bullets(c, right, M + CONTENT_W * 0.52, top, CONTENT_W * 0.46, 14.5, 24, 15)
    callout(
        c,
        "A working prototype of one flow, not a platform.",
        M,
        1.55 * inch,
        CONTENT_W * 0.55,
    )


def slide_demo(c: canvas.Canvas) -> None:
    background(c)
    header(c, "The demo", "Voice in. Calls out. Ops sees it.", 7)
    panels = [
        ("VOICE IN", "voice.jpeg", "Speak, or type if the bus is loud."),
        ("CALLS OUT", "calls.jpeg", "One call per rider bound for the stop."),
        ("OPS SEES IT", "ops.jpeg", "Alert, call and audit trail together."),
    ]
    gap = 0.42 * inch
    w = (CONTENT_W - 2 * gap) / 3
    h = w / 1.661
    top = H - 2.52 * inch
    x = M
    for label, name, caption in panels:
        c.setFillColor(FOREST)
        c.setFont(SANS_BOLD, 9)
        c.drawString(x, top + 0.1 * inch, clean(label))
        c.drawImage(
            str(IMG_DIR / name),
            x,
            top - h,
            w,
            h,
            preserveAspectRatio=True,
            anchor="c",
        )
        c.setStrokeColor(LINE)
        c.setLineWidth(1)
        c.rect(x, top - h, w, h, stroke=1, fill=0)
        c.setFillColor(MUTED)
        c.setFont(SANS, 9.5)
        c.drawString(x, top - h - 16, clean(caption))
        x += w + gap
    paragraph(
        c,
        "Screens from the running prototype. The seeded Pune -> Mumbai trip is the same one used in the video.",
        M,
        1.55 * inch,
        CONTENT_W,
        11.5,
        17,
        MUTED,
    )


def slide_why_now(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Why now", "The pieces only recently fit together.", 8)
    bullets(
        c,
        [
            "Indic speech recognition became usable. Models now handle code-switched Hindi and Marathi at a quality that did not exist two years ago.",
            "Outbound calling is an API. No telephony team, no hardware, per-minute pricing.",
            "Bus operations are already digital at the edge. WhatsApp manifests and UPI payments mean the operator has a smartphone, and a number for every rider.",
            "No new hardware on the bus. The conductor's phone is the terminal.",
        ],
        M,
        y - 0.1 * inch,
        CONTENT_W * 0.8,
        15.5,
        26,
        18,
    )
    callout(
        c,
        "The hard part is not the model. It is earning the conductor's trust on a moving bus.",
        M,
        1.75 * inch,
        CONTENT_W * 0.72,
        12,
    )


def slide_market(c: canvas.Canvas) -> None:
    background(c)
    header(c, "Market", "Bottom-up, because top-down bus counts are noisy.", 9)
    w = (CONTENT_W - 2 * 0.3 * inch) / 3
    top = H - 2.45 * inch
    blocks = [
        ("Beachhead, year 1", "15 operators x 30 buses\n= 450 buses\n\nx Rs 750 / bus / month\n= Rs 3.4 L MRR\n~ Rs 40 L ARR"),
        ("Serviceable", "~40,000 private\nintercity buses\n\nx Rs 9,000 / year\n= ~Rs 36 Cr"),
        ("Total", "~1.5 M registered buses,\n~60% commercial\n\nx Rs 9,000 / year\n= ~Rs 810 Cr"),
    ]
    x = M
    for i, (label, body) in enumerate(blocks):
        card(c, x, top, w, 2.5 * inch, fill=FOREST if i == 0 else SURFACE)
        c.setFillColor(HexColor("#9FBDB0") if i == 0 else MUTED)
        c.setFont(SANS_BOLD, 9.5)
        c.drawString(x + 16, top - 26, clean(label.upper()))
        ty = top - 56
        c.setFont(SANS_BOLD if i == 0 else SANS, 13.5)
        for line in body.split("\n"):
            c.setFillColor(CREAM if i == 0 else INK)
            c.drawString(x + 16, ty, clean(line))
            ty -= 19
        x += w + 0.3 * inch
    paragraph(
        c,
        "The arithmetic is the point. If the top-down number is challenged, fall back to the beachhead: 450 buses is a business.",
        M,
        1.45 * inch,
        CONTENT_W * 0.85,
        11.5,
        17,
        MUTED,
    )


def slide_model(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Business model", "Charge the operator, never the rider.", 10)
    bullets(
        c,
        [
            "Rs 500-1,000 per bus per month, billed to the operator.",
            "Alternative: Rs 3 per connected call, for operators who prefer usage pricing.",
            "Trial: 30 days free on one route; convert on measured missed-stop reduction.",
            "No rider charges. The rider is the beneficiary, not the customer.",
            "Expansion revenue from scheduling and rider ETA, sold to the same buyer.",
        ],
        M,
        y,
        CONTENT_W * 0.8,
        15.5,
        26,
        18,
    )


def slide_gtm(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Go to market", "One route that works beats ten onboarded.", 11)
    top = y - 0.05 * inch
    para_w = CONTENT_W * 0.45
    paragraph(c, "BEACHHEAD", M, top, para_w, 10, 14, GREEN, SANS_BOLD)
    bullets(
        c,
        [
            "One intercity operator on Pune -> Mumbai, 20-30 buses.",
            "One route, one conductor cohort, 30 days.",
            "Buyer: the owner or ops head, not IT.",
            "The pitch is a complaint number, not a dashboard.",
        ],
        M,
        top - 0.32 * inch,
        para_w,
        13.5,
        23,
        14,
    )

    x2 = M + CONTENT_W * 0.55
    paragraph(c, "90-DAY LAUNCH", x2, top, para_w, 10, 14, GREEN, SANS_BOLD)
    bullets(
        c,
        [
            "Weeks 1-4: three operators, instrument connect rate and missed-stop reports.",
            "Weeks 5-8: price test, conductor onboarding in one shift.",
            "Weeks 9-12: case study, ten paid routes.",
            "Channels: operator associations, body builders, then aggregators.",
        ],
        x2,
        top - 0.32 * inch,
        para_w,
        13.5,
        23,
        14,
    )
    callout(
        c,
        "Not in year one: a rider app, demand aggregation, or a consumer brand.",
        M,
        1.55 * inch,
        CONTENT_W * 0.68,
        12,
    )


def slide_deps(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Dependencies", "What we rent, what it costs, how it fails.", 12)
    y = table(
        c,
        ["Dependency", "Role", "Cost model", "Failure mode", "Mitigation"],
        [
            [
                "Bolna",
                "Outbound calls, agent orchestration",
                "Per minute",
                "Credits, account approval, Indian number rules",
                "Provider abstraction; mock is the default; a second vendor can be added",
            ],
            [
                "Sarvam",
                "Indic speech-to-text",
                "Per audio second",
                "Key outage, rate limits",
                "Deepgram fallback; Type tab always available",
            ],
            [
                "Deepgram",
                "Hindi fallback STT",
                "Per minute",
                "Weaker on heavy code-switching",
                "Fallback only; transcript is editable",
            ],
            [
                "Turso",
                "Hosted SQLite",
                "Free tier, then usage",
                "Quota or region latency",
                "Compose defaults to local SQLite",
            ],
            [
                "Cloudflare Tunnel",
                "Public webhook path",
                "Free",
                "Quick tunnels change hostname",
                "Named tunnel in production",
            ],
            [
                "TRAI / DLT",
                "Legal calling in India",
                "Compliance cost",
                "Rules for commercial voice calls",
                "Consent captured at booking; explicit opt-out is terminal",
            ],
        ],
        M,
        y - 0.05 * inch,
        CONTENT_W,
        [0.13, 0.20, 0.15, 0.24, 0.28],
        9.5,
        8.5,
        9,
    )
    paragraph(
        c,
        "No LLM sits in the critical path. Intent matching is deterministic, so cost per trip is predictable and the demo works offline.",
        M,
        y - 0.34 * inch,
        CONTENT_W * 0.9,
        10.5,
        15,
        MUTED,
    )


def slide_risks(c: canvas.Canvas) -> None:
    background(c)
    y = header(c, "Risk", "What could go wrong, and what we do about it.", 13)
    bullets(
        c,
        [
            "Operators do not answer unknown numbers. Operator-branded caller ID, a short callback window, one retry only.",
            "Conductors will not speak into a phone on a moving bus. One button, one phrase, and the tap still works.",
            "Speech recognition fails on a noisy bus. Type tab, editable transcript, no silent failure.",
            "Data protection. Phone numbers are masked in the UI; audio is discarded after transcription; only the transcript is stored.",
        ],
        M,
        y,
        CONTENT_W * 0.82,
        15,
        24,
        18,
    )
    callout(
        c,
        "Naming the risk before the judge does is cheaper than defending it later.",
        M,
        1.2 * inch,
        CONTENT_W * 0.66,
        11.5,
    )


def slide_roadmap(c: canvas.Canvas) -> None:
    background(c, FOREST)
    c.setFillColor(CREAM)
    c.setFont(SANS_BOLD, 9)
    c.drawString(M, H - 0.62 * inch, "NEXT")
    c.setFont(SERIF_BOLD, 34)
    c.drawString(M, H - 1.25 * inch, "Roadmap and ask")

    c.setFillColor(HexColor("#CFE0D6"))
    c.setFont(SANS_BOLD, 10)
    c.drawString(M, H - 1.95 * inch, "NEXT 90 DAYS")
    c.setFont(SANS, 12.5)
    items = [
        "Voice arrival in the conductor flow",
        "Live Bolna calls on a named tunnel",
        "Route-level ETA for riders",
        "Operator dashboard: missed-stop rate, connect rate, issue trends",
    ]
    ty = H - 2.28 * inch
    for item in items:
        c.setFillColor(HexColor("#9FBDB0"))
        c.circle(M + 3, ty + 4, 2.2, stroke=0, fill=1)
        c.setFillColor(CREAM)
        c.drawString(M + 14, ty, clean(item))
        ty -= 0.27 * inch

    c.setFillColor(HexColor("#CFE0D6"))
    c.setFont(SANS_BOLD, 10)
    c.drawString(W / 2 + 0.2 * inch, H - 1.95 * inch, "ROUND 3")
    c.setFillColor(CREAM)
    c.setFont(SANS, 12.5)
    c.drawString(W / 2 + 0.2 * inch, H - 2.28 * inch, "Three paying operators, ten routes,")
    c.drawString(W / 2 + 0.2 * inch, H - 2.55 * inch, "one published case study.")

    c.setFillColor(HexColor("#E8F1EB"))
    c.setFont(SERIF_BOLD, 25)
    statement = [
        "The Round 3 milestone is not a new feature.",
        "It is one operator paying for a route that works.",
    ]
    sy = 3.7 * inch
    for line in statement:
        c.drawString(M, sy, clean(line))
        sy -= 0.45 * inch

    c.setStrokeColor(HexColor("#3B6B57"))
    c.line(M, 1.55 * inch, W - M, 1.55 * inch)
    c.setFillColor(HexColor("#CFE0D6"))
    c.setFont(SANS, 11)
    c.drawString(M, 1.2 * inch, "Team: Nachiket Kanadari, solo - product and engineering.")
    c.drawString(M, 0.93 * inch, "Ask: intros to intercity operators in Maharashtra and Karnataka.")


SLIDES = [
    slide_title,
    slide_problem,
    slide_users,
    slide_loop,
    slide_voice,
    slide_built,
    slide_demo,
    slide_why_now,
    slide_market,
    slide_model,
    slide_gtm,
    slide_deps,
    slide_risks,
    slide_roadmap,
]


def main() -> None:
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("BusFeed - Build for Bharat Round 2")
    c.setAuthor("Nachiket Kanadari")
    c.setSubject("Voice-first operations for Indian bus travel")
    for slide in SLIDES:
        slide(c)
        c.showPage()
    c.save()
    size_kb = OUT.stat().st_size / 1024
    print(f"wrote {OUT} ({len(SLIDES)} pages, {size_kb:.0f} KB)")


if __name__ == "__main__":
    main()
