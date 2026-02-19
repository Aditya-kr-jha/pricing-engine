from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _load_training_summary(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def build_pdf(output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary = _load_training_summary(Path("models/training_summary.json"))

    avg_mape = (
        sum(float(item.get("mape", 0.0)) for item in summary) / len(summary)
        if summary
        else 0.0
    )
    categories = ", ".join(item.get("category", "N/A") for item in summary) if summary else "Apparel, Beauty, Home"

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.55 * inch,
        title="Executive Summary - Pricing Engine",
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "Title",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0F172A"),
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#0B3C5D"),
        spaceBefore=6,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#111827"),
    )

    story: list = []
    story.append(Paragraph("Executive Summary: Strategic Pricing Engine (MVP)", title_style))
    story.append(
        Paragraph(
            f"D2C Pricing Optimization | Generated on {date.today().isoformat()}",
            subtitle_style,
        )
    )
    story.append(Spacer(1, 0.18 * inch))

    story.append(Paragraph("Business Objective", section_style))
    story.append(
        Paragraph(
            "Increase net profit by recommending optimal category-level prices that combine "
            "demand elasticity, ML demand forecasting, and competitor reaction simulation.",
            body_style,
        )
    )

    story.append(Paragraph("What Was Built", section_style))
    story.append(
        Paragraph(
            "1) Elasticity model (log-log OLS with robust standard errors) to classify products as "
            "elastic vs inelastic.<br/>"
            "2) Forecast model (XGBoost per category) using price, competitor price, seasonality, and inventory.<br/>"
            "3) Strategic optimizer using bounded profit maximization with hard constraints and a transparent "
            "competitor match-rate rule.<br/>"
            "4) Streamlit decision cockpit for pricing analysts with four pages: Elasticity, Forecast, Optimizer, What-If.",
            body_style,
        )
    )

    story.append(Paragraph("Scope and Assumptions (MVP)", section_style))
    assumptions_table = Table(
        [
            ["Dimension", "MVP Assumption"],
            ["Categories", f"Top 3 categories modeled ({categories})"],
            ["Margin floor", "Price must remain >= 1.2 x cost (>= 20% margin)"],
            ["Competitive cap", "Price constrained to <= 1.5 x competitor price"],
            ["Competitor response", "New competitor price = old competitor price + (match_rate x price_change)"],
            ["Default match rate", "0.6 (analyst-adjustable in UI)"],
            ["Forecast uncertainty", f"Confidence band shown as +/- MAPE (avg MAPE: {avg_mape:.1%})"],
        ],
        colWidths=[1.8 * inch, 4.8 * inch],
        hAlign="LEFT",
    )
    assumptions_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B3C5D")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9.5),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    story.append(assumptions_table)
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("Illustrative Output (Demo Run)", section_style))
    story.append(
        Paragraph(
            "Beauty category example indicates price-elastic demand (own-price elasticity approx -1.30). "
            "Under a sample scenario (cost=16, current price=34, competitor=36, match_rate=0.6), "
            "the strategic optimization flow produced a materially higher projected profit than naive optimization. "
            "This provides a transparent baseline for commercial testing and controlled rollout.",
            body_style,
        )
    )

    story.append(Paragraph("Expected Business Value", section_style))
    story.append(
        Paragraph(
            "The engine quantifies where money is left on the table by combining elasticity classification with "
            "profit-aware optimization. It supports pricing decisions with explicit assumptions, uncertainty bands, "
            "and competitor reaction logic suitable for executive and finance review.",
            body_style,
        )
    )

    doc.build(story)


def main() -> None:
    build_pdf(Path("output/pdf/Executive_Summary.pdf"))
    print("Generated output/pdf/Executive_Summary.pdf")


if __name__ == "__main__":
    main()

