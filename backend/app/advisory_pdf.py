"""
Renders the buffer-stock intervention advisory as a real PDF — replaces the
"Export Advisory PDF" button's previous fake setTimeout animation.

Pure-Python (reportlab), not an HTML-render library like WeasyPrint: WeasyPrint needs
Pango/Cairo/GDK-Pixbuf system libraries that are a known pain to install on Windows,
reportlab is a plain `pip install` with zero system dependencies.

Renders straight off the same dict get_onion_forecast()/get_tur_forecast()/
MOCK_COMMODITIES already produce — no separate PDF-specific data model.
"""
import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

INK = colors.HexColor("#1B2422")
INK_DIM = colors.HexColor("#57635C")
GOLD = colors.HexColor("#9C6417")
VERMILION = colors.HexColor("#A3341F")
MOONG = colors.HexColor("#4E6B2A")
LINE = colors.HexColor("#DAD3BC")
PANEL = colors.HexColor("#F3EFE3")

styles = getSampleStyleSheet()
EYEBROW = ParagraphStyle("eyebrow", parent=styles["Normal"], fontName="Helvetica-Bold",
                          fontSize=8.5, textColor=GOLD, spaceAfter=2)
TITLE = ParagraphStyle("title", parent=styles["Normal"], fontName="Helvetica-Bold",
                        fontSize=19, textColor=INK, spaceAfter=2, leading=23)
META = ParagraphStyle("meta", parent=styles["Normal"], fontName="Helvetica",
                       fontSize=9, textColor=INK_DIM, spaceAfter=14)
H2 = ParagraphStyle("h2", parent=styles["Normal"], fontName="Helvetica-Bold",
                     fontSize=12.5, textColor=INK, spaceBefore=16, spaceAfter=6)
BODY = ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica",
                       fontSize=10, textColor=INK, leading=14.5)
HEADLINE = ParagraphStyle("headline", parent=styles["Normal"], fontName="Helvetica-Bold",
                           fontSize=13, textColor=INK, leading=17, spaceAfter=6)
CELL_LABEL = ParagraphStyle("cellLabel", parent=styles["Normal"], fontName="Helvetica",
                             fontSize=7.5, textColor=INK_DIM)
CELL_VALUE = ParagraphStyle("cellValue", parent=styles["Normal"], fontName="Helvetica-Bold",
                             fontSize=13, textColor=INK)
FACTOR_NAME = ParagraphStyle("factorName", parent=styles["Normal"], fontName="Helvetica-Bold",
                              fontSize=9.5, textColor=INK)
FACTOR_DESC = ParagraphStyle("factorDesc", parent=styles["Normal"], fontName="Helvetica",
                              fontSize=8, textColor=INK_DIM)
FACTOR_VAL = ParagraphStyle("factorVal", parent=styles["Normal"], fontName="Helvetica-Bold",
                             fontSize=9.5, alignment=TA_RIGHT)
FOOTER = ParagraphStyle("footer", parent=styles["Normal"], fontName="Helvetica",
                         fontSize=8, textColor=INK_DIM)


def _strong_to_b(html: str) -> str:
    return html.replace("<strong>", "<b>").replace("</strong>", "</b>")


def _format_price(value, unit: str) -> str:
    # reportlab's base-14 fonts (Helvetica) have no glyph for ₹ regardless of platform —
    # rather than depend on a specific system/embedded font being available wherever this
    # runs, render the currency as "Rs." here. The web UI still shows the real ₹ symbol;
    # this is a PDF-base-font limitation only, not a display choice for the app itself.
    if unit.startswith("₹"):
        return f"Rs. {value:g}{unit[1:]}"
    return f"{value:g} {unit}"


def _display_unit(unit: str) -> str:
    return "Rs./kg" if unit == "₹/kg" else unit


def _risk_color(risk: int) -> colors.Color:
    if risk >= 65:
        return VERMILION
    if risk >= 40:
        return GOLD
    return MOONG


def build_advisory_pdf(data: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=20 * mm, bottomMargin=16 * mm, leftMargin=20 * mm, rightMargin=20 * mm,
        title=f"{data['label']} — Intervention Advisory",
    )

    unit = data["unit"]
    period_word = "month" if data.get("periodUnit") == "month" else "day"
    horizon = len(data["forecast"]) - 1
    last_price = data["hist"][-1]
    projected_price = data["forecast"][-1]
    generated = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")

    story = []

    story.append(Paragraph("DEPARTMENT OF CONSUMER AFFAIRS &nbsp;&middot;&nbsp; MANDI PULSE", EYEBROW))
    story.append(Paragraph("Intervention Advisory", TITLE))
    story.append(Paragraph(
        f"{data['label']} ({_display_unit(unit)}) &middot; {data['model']} &middot; generated {generated}", META
    ))
    story.append(HRFlowable(width="100%", thickness=0.75, color=LINE, spaceAfter=14))

    # --- Forecast summary ---
    story.append(Paragraph("Forecast summary", H2))
    story.append(Paragraph(_strong_to_b(data["alertHeadline"]), HEADLINE))
    story.append(Paragraph(data["alertBody"], BODY))
    story.append(Spacer(1, 10))

    stat_table = Table(
        [
            [
                Paragraph("LAST KNOWN PRICE", CELL_LABEL),
                Paragraph("PROJECTED PRICE", CELL_LABEL),
                Paragraph("RISK LEVEL", CELL_LABEL),
            ],
            [
                Paragraph(_format_price(last_price, unit), CELL_VALUE),
                Paragraph(_format_price(projected_price, unit), CELL_VALUE),
                Paragraph(data["riskLabel"], ParagraphStyle(
                    "riskVal", parent=CELL_VALUE, textColor=_risk_color(data["risk"])
                )),
            ],
        ],
        colWidths=[56 * mm, 56 * mm, 56 * mm],
    )
    stat_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PANEL),
        ("BOX", (0, 0), (-1, -1), 0.75, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.75, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(stat_table)

    # --- Buffer stock recommendation ---
    story.append(Paragraph("Buffer stock recommendation", H2))
    story.append(Paragraph(data["memoBody"], BODY))
    story.append(Spacer(1, 10))

    memo_table = Table(
        [
            [Paragraph("SUGGESTED RELEASE", CELL_LABEL), Paragraph("INTERVENTION WINDOW", CELL_LABEL)],
            [Paragraph(data["memoQty"], CELL_VALUE), Paragraph(data["memoWindow"], CELL_VALUE)],
        ],
        colWidths=[84 * mm, 84 * mm],
    )
    memo_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PANEL),
        ("BOX", (0, 0), (-1, -1), 0.75, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.75, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(memo_table)

    # --- Explainability ---
    story.append(Paragraph("Why this forecast — major price drivers", H2))
    story.append(Paragraph(
        f"Relative contribution of each factor to the {horizon}-{period_word} forecasted price movement "
        f"(SHAP-based attribution).", BODY
    ))
    story.append(Spacer(1, 8))

    factor_rows = [[Paragraph("FACTOR", CELL_LABEL), "", Paragraph("CONTRIBUTION", CELL_LABEL)]]
    for f in data["factors"]:
        sign = "+" if f["dir"] == "pos" else "−"
        color = VERMILION if f["dir"] == "pos" else MOONG
        factor_rows.append([
            Paragraph(f["name"], FACTOR_NAME),
            Paragraph(f["desc"], FACTOR_DESC),
            Paragraph(f"{sign}{f['val']}%", ParagraphStyle(
                "fv", parent=FACTOR_VAL, textColor=color
            )),
        ])
    factor_table = Table(factor_rows, colWidths=[45 * mm, 93 * mm, 30 * mm])
    factor_table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, LINE),
        ("LINEBELOW", (0, 1), (-1, -2), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(factor_table)

    story.append(Spacer(1, 22))
    story.append(HRFlowable(width="100%", thickness=0.5, color=LINE, spaceAfter=6))
    story.append(Paragraph(
        "Mandi Pulse — Predictive Price Intelligence &amp; Buffer Stock Decision Support. "
        "Prototype build · demo data · internal hackathon. This advisory is generated "
        "from a machine-learning forecast and is intended to support, not replace, departmental review.",
        FOOTER,
    ))

    doc.build(story)
    return buf.getvalue()
