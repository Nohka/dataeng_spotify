#!/usr/bin/env python3
"""Build the Project 3 PDFs from Markdown and validated results."""

from __future__ import annotations

import argparse
import csv
from datetime import date, timedelta
import html
import json
from pathlib import Path
import re

from PIL import Image
from reportlab import rl_config
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A0, A4, portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph,
    Spacer, Table, TableStyle,
)


ROOT = Path(__file__).resolve().parent
SNAPSHOT_ID = "caa2137db86144f890203e05991bc1d7"
SELECTED_WEEK = "2026-11-30"
REPOSITORY = "https://github.com/Nohka/dataeng_spotify"
INK = colors.HexColor("#163047")
BLUE = colors.HexColor("#2d5798")
TEAL = colors.HexColor("#087f5b")
ORANGE = colors.HexColor("#bc6b29")
MUTED = colors.HexColor("#526675")
PALE = colors.HexColor("#f0f5f8")
MINT = colors.HexColor("#e5f4ed")
LINE = colors.HexColor("#d8e1e8")
PREVIOUS = colors.HexColor("#b6c5d0")


def register_fonts(directory: Path) -> None:
    """Use one Unicode font family in both documents."""
    for suffix, filename in [
        ("", "DejaVuSans.ttf"), ("-Bold", "DejaVuSans-Bold.ttf"),
        ("-Italic", "DejaVuSans-Oblique.ttf"),
        ("-BoldItalic", "DejaVuSans-BoldOblique.ttf"),
    ]:
        path = directory / filename
        if not path.is_file():
            raise FileNotFoundError(f"Required font does not exist: {path}")
        pdfmetrics.registerFont(TTFont(f"DejaVu{suffix}", str(path)))
    pdfmetrics.registerFontFamily(
        "DejaVu", normal="DejaVu", bold="DejaVu-Bold",
        italic="DejaVu-Italic", boldItalic="DejaVu-BoldItalic",
    )


def inline(text: str) -> str:
    """Convert the limited Markdown inline syntax to paragraph markup."""
    links: list[tuple[str, str]] = []

    def link(match: re.Match) -> str:
        label, target = match.groups()
        links.append((label, target))
        return f"LINKTOKEN{len(links) - 1}END"

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)
    text = html.escape(text.replace("`", "")).replace("&lt;br/&gt;", "<br/>")
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"&lt;(https?://[^&]+)&gt;", r"\1", text)
    for index, (label, target) in enumerate(links):
        if not target.startswith("http"):
            relative = (ROOT / target).resolve().relative_to(ROOT.parent)
            target = f"{REPOSITORY}/blob/main/{relative.as_posix()}"
        replacement = (
            f'<link href="{html.escape(target, quote=True)}" color="#2d5798">'
            f'{html.escape(label.replace("`", ""))}</link>'
        )
        text = text.replace(f"LINKTOKEN{index}END", replacement)
    return text


def plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"[*`]", "", text).strip()


def sections(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    name = "header"
    lines: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            result[name] = "\n".join(lines).strip()
            name, lines = line[3:].strip(), []
        else:
            lines.append(line)
    result[name] = "\n".join(lines).strip()
    return result


def labeled(section: str, label: str) -> str:
    match = re.search(
        rf"\*\*{re.escape(label)}:\*\*\s*(.*?)(?=\n\n|\n\*\*|\Z)",
        section, re.S,
    )
    if not match:
        raise ValueError(f"Missing Markdown field: {label}")
    return " ".join(match.group(1).split())


def integer(value: str | int | float) -> int:
    return int(float(str(value).replace(",", "")))


def number(value: str) -> int | None:
    return None if value in ("", "nan", "None") else integer(value)


def read_results() -> dict:
    directory = ROOT / "results"
    validation = json.loads((directory / "validation.json").read_text())
    if (
        validation["snapshot"]["snapshot_id"] != SNAPSHOT_ID
        or validation["week"] != SELECTED_WEEK
        or validation["breakout_week"] != SELECTED_WEEK
        or validation["country"] != "ee"
    ):
        raise ValueError("Results differ from the frozen analysis. Update the narrative before a new build.")
    checks = validation["checks"]
    if not checks or any(value is not True for key, value in checks.items()
                         if key != "source_update_requests"):
        raise ValueError("Analytical validation did not pass.")
    if checks.get("source_update_requests") != 0:
        raise ValueError("The analytical check must not request a source update.")
    result = {"validation": validation}
    for question, stem in [("q2", "top_songs"), ("q4", "breakouts")]:
        for scope in ("all_artists", "estonian_artists"):
            path = directory / f"{question}_{stem}_{scope}.csv"
            with path.open(newline="", encoding="utf-8") as source:
                rows = list(csv.DictReader(source))
            if not rows:
                raise ValueError(f"No analytical rows: {path}")
            result[f"{question}_{scope}"] = rows
    return result


def candidate_rows(data: dict) -> list[tuple[str, dict]]:
    selections = [
        ("All artists", "q4_all_artists", "VOGUE", None),
        ("All artists", "q4_all_artists", "The Christmas Song", "Nat King Cole"),
        ("Estonian artists", "q4_estonian_artists", "eurokraav", None),
        ("Estonian artists", "q4_estonian_artists", "push it", None),
    ]
    rows = []
    for scope, key, title, artist in selections:
        matches = [row for row in data[key] if row["track_name"].casefold().startswith(title.casefold())
                   and (artist is None or artist in row["artist_names"])]
        if len(matches) != 1:
            raise ValueError(f"Expected one selected candidate: {title}, {artist}")
        rows.append((scope, matches[0]))
    return rows


def candidate_title(row: dict) -> str:
    """Use the source document's short titles for two long release titles."""
    for title in ("VOGUE", "The Christmas Song"):
        if row["track_name"].startswith(title):
            return title
    return row["track_name"]


def market_table(data: dict) -> list[list[str]]:
    rows = [["Result", "All artists", "Verified Estonian artists"]]
    metrics = [data["validation"]["results"][key]["displayed_market_metrics"]
               for key in ("all_artists", "estonian_artists")]
    for label, key in [
        ("Chart streams", "Chart streams"), ("Distinct charted songs", "Charted songs"),
        ("Change from previous week", "Change from previous week"),
    ]:
        rows.append([label, *(item[key] for item in metrics)])
    leaders = [data[f"q2_{key}"][0] for key in ("all_artists", "estonian_artists")]
    rows.extend([
        ["Leading song", *(item["track_name"] for item in leaders)],
        ["Leader's chart streams", *(f'{integer(item["weekly_streams"]):,}' for item in leaders)],
        ["Leader's weekly change", *(f'{float(item["stream_growth_pct_wow"]):+.1f}%' for item in leaders)],
    ])
    return rows


def breakout_table(data: dict) -> list[list[str]]:
    rows = [["Candidate", "Previous\nstreams", "Current\nstreams", "Gain", "Growth"]]
    for scope, item in candidate_rows(data):
        previous = number(item["prev_week_streams"])
        label = candidate_title(item)
        if "Nat King Cole" in item["artist_names"]:
            label += " — Nat King Cole"
        if scope == "Estonian artists":
            label += " — Estonian selection"
        rows.append([
            label, "No observation" if previous is None else f"{previous:,}",
            f'{integer(item["weekly_streams"]):,}',
            f'{integer(item["stream_gain_wow"]):,}',
            "Unavailable" if not item["stream_growth_pct_wow"]
            else f'{float(item["stream_growth_pct_wow"]):+.1f}%',
        ])
    return rows


class ReportDocument(BaseDocTemplate):
    def __init__(self, path: Path, team: str):
        super().__init__(
            str(path), pagesize=A4, leftMargin=42, rightMargin=42,
            topMargin=38, bottomMargin=42, title="Project 3 retrospective", author=team,
        )
        self.ai_page: int | None = None
        self.last_page = 0
        self.addPageTemplates(PageTemplate(
            id="report", frames=[Frame(
                self.leftMargin, self.bottomMargin, self.width, self.height,
                leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
            )], onPage=self.footer,
        ))

    def afterFlowable(self, flowable) -> None:
        self.last_page = self.page
        if isinstance(flowable, Paragraph) and flowable.getPlainText() == "AI assessment":
            self.ai_page = self.page

    def footer(self, page: canvas.Canvas, document) -> None:
        page.setFont("DejaVu", 11)
        page.setFillColor(MUTED)
        page.drawString(42, 23, "Spotify Charts Warehouse · Project 3")
        page.drawRightString(A4[0] - 42, 23, str(document.page))


def report_table(rows: list[list[str]], styles: dict, width: float) -> Table:
    count = len(rows[0])
    fractions = {3: [0.42, 0.29, 0.29], 5: [0.34, 0.18, 0.17, 0.14, 0.17]}
    if rows[0][0] == "Member":
        fractions[3] = [0.27, 0.58, 0.15]
    cells = [[Paragraph(inline(cell.replace("\n", " ")), styles["cell"]) for cell in row]
             for row in rows]
    table = Table(cells, colWidths=[width * part for part in fractions[count]], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PALE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, LINE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def build_report(text: str, data: dict, team: str) -> None:
    base = getSampleStyleSheet()["BodyText"]
    styles = {
        "body": ParagraphStyle("body", parent=base, fontName="DejaVu", fontSize=11,
                               leading=14.1, spaceAfter=5, textColor=INK),
        "cell": ParagraphStyle("cell", parent=base, fontName="DejaVu", fontSize=11,
                               leading=13.7, textColor=INK),
        "title": ParagraphStyle("title", parent=base, fontName="DejaVu-Bold", fontSize=21,
                                leading=25, spaceAfter=10, textColor=BLUE),
        "h2": ParagraphStyle("h2", parent=base, fontName="DejaVu-Bold", fontSize=14,
                             leading=18, spaceBefore=10, spaceAfter=6, keepWithNext=True,
                             textColor=BLUE),
        "h3": ParagraphStyle("h3", parent=base, fontName="DejaVu-Bold", fontSize=12,
                             leading=16, spaceBefore=8, spaceAfter=5, keepWithNext=True,
                             textColor=INK),
    }
    story = []
    lines = text.splitlines()
    position = 0
    while position < len(lines):
        line = lines[position].strip()
        if not line:
            position += 1
            continue
        if line.startswith("|"):
            table_lines = []
            while position < len(lines) and lines[position].strip().startswith("|"):
                table_lines.append(lines[position].strip())
                position += 1
            rows = [[cell.strip() for cell in line.strip("|").split("|")]
                    for line in table_lines if not re.match(r"^\|[\s:|\-]+\|$", line)]
            if rows[0][0] == "Result":
                rows = market_table(data)
            elif rows[0][0] == "Candidate":
                rows = breakout_table(data)
            story.extend([KeepTogether([report_table(rows, styles, A4[0] - 84)]), Spacer(1, 6)])
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            title = line[level:].strip()
            if title == "AI assessment":
                story.append(PageBreak())
            story.append(Paragraph(inline(title), styles["title" if level == 1 else f"h{min(level, 3)}"]))
            position += 1
            continue
        paragraph = [line]
        hard_breaks = lines[position].endswith("  ")
        position += 1
        if not re.match(r"^(?:-|\d+\.) ", line):
            while position < len(lines) and lines[position].strip() and not re.match(
                r"^(?:#|\||- |\d+\. )", lines[position].strip(),
            ):
                paragraph.append(lines[position].strip())
                position += 1
        value = ("<br/>" if hard_breaks else " ").join(paragraph)
        if value.startswith("- "):
            value = "• " + value[2:]
        story.append(Paragraph(inline(value), styles["body"]))
    document = ReportDocument(ROOT / "Retrospective.pdf", team)
    document.build(story)
    if document.last_page > 6:
        raise ValueError(f"Retrospective exceeds six pages: {document.last_page}")
    if document.ai_page is None or document.last_page != document.ai_page:
        raise ValueError("The AI assessment and references exceed one page.")
    print(f"Retrospective.pdf: {document.last_page} A4 pages; AI assessment: one page")


def paragraph(page: canvas.Canvas, text: str, x: float, top: float, width: float,
              size: float = 26, leading: float | None = None, bold: bool = False,
              color=INK) -> float:
    style = ParagraphStyle(
        "poster", fontName="DejaVu-Bold" if bold else "DejaVu", fontSize=size,
        leading=leading or size * 1.27, textColor=color, alignment=TA_LEFT,
    )
    item = Paragraph(inline(text), style)
    _, height = item.wrap(width, 10000)
    item.drawOn(page, x, top - height)
    return top - height


def rule(page: canvas.Canvas, x: float, y: float, width: float) -> None:
    page.setStrokeColor(LINE)
    page.setLineWidth(1.5)
    page.line(x, y, x + width, y)


def card(page: canvas.Canvas, x: float, top: float, width: float, height: float,
         background=PALE) -> tuple:
    page.setFillColor(background)
    page.roundRect(x, top - height, width, height, 18, stroke=0, fill=1)
    return x + 30, top - 30, width - 60, top - height + 25


def check_bottom(actual: float, minimum: float, section: str) -> None:
    if actual < minimum:
        raise ValueError(f"Poster content exceeds its panel: {section} ({minimum - actual:.1f} pt)")


def pipeline(page: canvas.Canvas, x: float, top: float, width: float) -> float:
    top = paragraph(page, "One tested path from source to dashboard", x, top, width, 31, bold=True)
    labels = [
        "Kaggle CSV\nsource", "Airflow +\nPostgreSQL raw",
        "dbt tests +\nDuckDB gold", "Immutable\nParquet snapshot", "Streamlit\ncharts + filters",
    ]
    gap = 31
    node = (width - gap * 4) / 5
    height = 102
    y = top - 18
    for index, label in enumerate(labels):
        left = x + index * (node + gap)
        page.setFillColor(colors.white)
        page.setStrokeColor(LINE)
        page.roundRect(left, y - height, node, height, 12, fill=1, stroke=1)
        paragraph(page, label.replace("\n", "<br/>"), left + 16, y - 19, node - 32, 24, bold=True)
        if index < 4:
            page.setStrokeColor(TEAL)
            page.setLineWidth(3)
            middle = y - height / 2
            page.line(left + node + 6, middle, left + node + gap - 7, middle)
            arrow = page.beginPath()
            arrow.moveTo(left + node + gap - 14, middle + 7)
            arrow.lineTo(left + node + gap - 7, middle)
            arrow.lineTo(left + node + gap - 14, middle - 7)
            page.drawPath(arrow)
    return y - height


def summary_table(page: canvas.Canvas, x: float, top: float, width: float, data: dict) -> float:
    widths = [width * fraction for fraction in (0.39, 0.27, 0.14, 0.20)]
    rows = [["Artist selection", "Chart streams", "Songs", "Weekly change"]]
    for key, label in [
        ("all_artists", "All artists"), ("estonian_artists", "Verified Estonian"),
    ]:
        metrics = data["validation"]["results"][key]["displayed_market_metrics"]
        rows.append([label, metrics["Chart streams"], metrics["Charted songs"],
                     metrics["Change from previous week"]])
    y = top
    for index, row in enumerate(rows):
        cursor = x
        for value, cell_width in zip(row, widths):
            paragraph(page, value, cursor, y, cell_width - 10, 23 if index == 0 else 25,
                      bold=index == 0)
            cursor += cell_width
        y -= 78 if index == 0 else 68
        rule(page, x, y + 9, width)
    return y


def legend(page: canvas.Canvas, x: float, top: float, items: list[tuple]) -> float:
    cursor = x
    for color, label in items:
        page.setFillColor(color)
        page.rect(cursor, top - 23, 19, 19, fill=1, stroke=0)
        paragraph(page, label, cursor + 29, top, 430, 21)
        cursor += pdfmetrics.stringWidth(label, "DejaVu", 21) + 67
    return top - 43


def leader_chart(page: canvas.Canvas, x: float, top: float, width: float, data: dict) -> float:
    y = paragraph(page, "Leading songs · chart streams per week", x, top, width, 29, bold=True)
    y = legend(page, x, y - 18, [(TEAL, "Current week"), (PREVIOUS, "Previous week")])
    rows = [(scope, data[f"q2_{key}"][0]) for scope, key in [
        ("All artists", "all_artists"), ("Verified Estonian artists", "estonian_artists"),
    ]]
    maximum = max(integer(row[field]) for _, row in rows
                  for field in ("weekly_streams", "prev_week_streams"))
    axis_max = ((maximum + 9999) // 10000) * 10000
    chart_width = width - 135
    for scope, row in rows:
        y = paragraph(page, f'{row["track_name"]}', x, y - 14, width, 29, bold=True)
        y = paragraph(page, f'{row["artist_names"].replace("|", " · ")} · {scope}',
                      x, y - 4, width, 22, color=MUTED) - 12
        for key, color in [("weekly_streams", TEAL), ("prev_week_streams", PREVIOUS)]:
            amount = integer(row[key])
            length = chart_width * amount / axis_max
            page.setFillColor(color)
            page.roundRect(x, y - 31, length, 28, 4, fill=1, stroke=0)
            paragraph(page, f"{amount:,}", x + length + 13, y, 130, 23, bold=True)
            y -= 41
        y -= 18
    rule(page, x, y, chart_width)
    for value in range(0, axis_max + 1, 10000):
        position = x + chart_width * value / axis_max
        page.setStrokeColor(LINE)
        page.line(position, y, position, y - 7)
        paragraph(page, f"{value:,}", position - (0 if value == 0 else 30), y - 13, 110, 20)
    return y - 56


def gain_chart(page: canvas.Canvas, x: float, top: float, width: float, data: dict) -> float:
    y = paragraph(page, "Selected candidates · weekly stream gain", x, top, width, 29, bold=True)
    y = legend(page, x, y - 18, [(BLUE, "Measured baseline"), (ORANGE, "No prior observation")])
    rows = candidate_rows(data)
    maximum = max(integer(row["stream_gain_wow"]) for _, row in rows)
    axis_max = ((maximum + 1999) // 2000) * 2000
    chart_width = width - 130
    for scope, row in rows:
        y = paragraph(page, candidate_title(row), x, y - 14, width, 28, bold=True)
        artists = row["artist_names"].replace("|", " · ")
        y = paragraph(page, f"{artists} · {scope}", x, y - 3, width, 21, color=MUTED) - 10
        value = integer(row["stream_gain_wow"])
        baseline = number(row["prev_week_streams"])
        page.setFillColor(ORANGE if baseline is None else BLUE)
        length = chart_width * value / axis_max
        page.roundRect(x, y - 31, length, 28, 4, fill=1, stroke=0)
        paragraph(page, f"+{value:,}", x + length + 12, y, 125, 23, bold=True)
        previous_rank = number(row["prev_week_best_rank"])
        current_rank = integer(row["best_rank"])
        previous_text = "unobserved" if previous_rank is None else str(previous_rank)
        y = paragraph(page, f"Best daily rank: {previous_text} → {current_rank}",
                      x, y - 42, width, 21, color=MUTED) - 13
    rule(page, x, y, chart_width)
    for value in range(0, axis_max + 1, 2000):
        position = x + chart_width * value / axis_max
        page.setStrokeColor(LINE)
        page.line(position, y, position, y - 7)
        paragraph(page, f"{value:,}", position - (0 if value == 0 else 25), y - 13, 100, 20)
    return y - 56


def build_poster(parts: dict[str, str], data: dict, team: str) -> None:
    width, height = portrait(A0)
    output = ROOT / "Poster.pdf"
    page = canvas.Canvas(str(output), pagesize=(width, height), invariant=1)
    page.setTitle("What’s Hot?! Music Trend Insights for Radio Hosts")
    page.setAuthor(team)
    margin, gap = 80, 48
    usable = width - 2 * margin
    column = (usable - gap) / 2
    logo = ROOT / "assets" / "ut-logo.png"
    if not logo.is_file():
        raise FileNotFoundError(logo)
    page.setFillColor(colors.white)
    page.rect(0, 0, width, height, fill=1, stroke=0)
    page.drawImage(str(logo), width - margin - 620, height - margin - 90,
                   width=620, height=620 * 139 / 1024, mask="auto")
    title = plain(parts["header"].splitlines()[0].removeprefix("# "))
    paragraph(page, title, margin, height - margin, usable - 700, 100, bold=True, color=TEAL)
    y = height - margin - 137
    paragraph(page, "Music Trend Insights for Radio Hosts", margin, y, usable, 46, bold=True)
    y -= 72
    paragraph(page, team, margin, y, usable, 27)
    y -= 80
    rule(page, margin, y, usable)

    x, top, inner, bottom = card(page, margin, y - 25, usable, 310, MINT)
    top = paragraph(page, parts["Business objective"], x, top, inner, 29, bold=True) - 24
    questions = parts["Two selected questions"].split("\n\n")
    for index, question in enumerate(questions):
        paragraph(page, question.replace("\n", " "), x + index * (inner + gap) / 2, top,
                  (inner - gap) / 2, 27)
    check_bottom(top - 145, bottom, "business questions")
    y -= 360

    y = pipeline(page, margin + 20, y, usable - 40)
    metadata = data["validation"]
    week = date.fromisoformat(metadata["week"])
    week_end = week + timedelta(days=6)
    y = paragraph(
        page, f'Estonia · Complete week: {week:%B %d}–{week_end:%B %d, %Y} · '
        f'Kaggle version {metadata["snapshot"]["dataset_version"]}',
        margin + 20, y - 21, usable - 40, 24, color=MUTED,
    ) - 37

    panel_height = 1535
    left = card(page, margin, y, column, panel_height, MINT)
    right = card(page, margin + column + gap, y, column, panel_height)
    finding1 = next(key for key in parts if key.startswith("Finding 1:"))
    finding2 = next(key for key in parts if key.startswith("Finding 2:"))
    x, top, inner, bottom = left
    top = paragraph(page, finding1, x, top, inner, 35, bold=True, color=TEAL) - 25
    top = summary_table(page, x, top, inner, data) - 22
    top = leader_chart(page, x, top, inner, data) - 18
    top = paragraph(page, "**Interpretation:** " + labeled(parts[finding1], "Interpretation"),
                    x, top, inner, 25) - 20
    top = paragraph(page, "**Limit:** " + labeled(parts[finding1], "Limit"),
                    x, top, inner, 24, color=MUTED)
    top = paragraph(page, "Market overview in Streamlit", x, top - 35, inner, 29, bold=True) - 12
    screenshot = ROOT.parent / "spotify_charts_pipeline/dashboard/evidence/market-overview.png"
    with Image.open(screenshot) as capture:
        image = capture.crop((0, round(capture.height * 0.16), capture.width, round(capture.height * 0.41)))
        screenshot_height = inner * image.height / image.width
        page.drawImage(ImageReader(image), x, top - screenshot_height, inner, screenshot_height)
    top = paragraph(page, "Dashboard capture from Kaggle v185. Track artwork from Spotify.",
                    x, top - screenshot_height - 10, inner, 21, color=MUTED)
    check_bottom(top, bottom, "market findings and dashboard image")

    x, top, inner, bottom = right
    top = paragraph(page, finding2, x, top, inner, 35, bold=True, color=BLUE) - 25
    top = paragraph(page, "Candidates had no observation, or a best daily rank worse than 20, "
                    "in the previous week. Both adjacent country weeks must be complete.",
                    x, top, inner, 25) - 23
    top = gain_chart(page, x, top, inner, data) - 15
    top = paragraph(page, "**Interpretation:** " + labeled(parts[finding2], "Interpretation"),
                    x, top, inner, 25) - 18
    top = paragraph(page, "**Limit:** " + labeled(parts[finding2], "Limit"),
                    x, top, inner, 24, color=MUTED)
    top = paragraph(page, "Compare the same data version", x, top - 35, inner, 29,
                    bold=True, color=BLUE) - 12
    top = paragraph(page, labeled(parts["Version and dashboard"], "Version note"),
                    x, top, inner, 24)
    check_bottom(top, bottom, "breakout findings and version note")
    y -= panel_height + 32

    x, top, inner, bottom = card(page, margin, y, usable, 350)
    top = paragraph(page, "Correctness, design, and limits", x, top, inner, 32, bold=True,
                    color=BLUE) - 18
    left_text = parts["Correctness and filter behavior"].splitlines()
    left_text = [line[2:] for line in left_text if line.startswith("- ")]
    body = " ".join(left_text[:4] + [left_text[-1]])
    end = paragraph(page, body, x, top, (inner - gap) / 2, 24)
    end2 = paragraph(page, parts["Design choices and limits"].replace("\n", " "),
                     x + (inner + gap) / 2, top, (inner - gap) / 2, 24)
    check_bottom(min(end, end2), bottom, "correctness and design")
    y -= 382

    qr_size = 205
    qr = QrCodeWidget(REPOSITORY)
    x0, y0, x1, y1 = qr.getBounds()
    drawing = Drawing(qr_size, qr_size, transform=[
        qr_size / (x1 - x0), 0, 0, qr_size / (y1 - y0), 0, 0,
    ])
    drawing.add(qr)
    renderPDF.draw(drawing, page, width - margin - qr_size, y - qr_size)
    text_width = usable - qr_size - 50
    y = paragraph(page, "Repository and reproducible evidence", margin, y, text_width, 31,
                  bold=True, color=BLUE) - 12
    y = paragraph(page, f"[{REPOSITORY}]({REPOSITORY})", margin, y, text_width, 24) - 9
    y = paragraph(page, "Submission version: see the root README. Snapshot: "
                  f'`{metadata["snapshot"]["snapshot_id"]}`', margin, y, text_width, 21) - 9
    y = paragraph(page, "Source: Kaggle, Spotify Charts (Daily Updated). "
                  "Definitions and checks: project3/README.md. AI use: AI_DISCLOSURE.md.",
                  margin, y, text_width, 21, color=MUTED) - 10
    contributions = labeled(parts["Repository, references, and credits"], "Contributions")
    y = paragraph(page, contributions, margin, y, text_width, 20, color=MUTED)
    check_bottom(y, margin, "repository and credits")
    page.showPage()
    if page.getPageNumber() != 2:
        raise ValueError("The poster must have one A0 page.")
    page.save()
    print("Poster.pdf: one A0 portrait page; charts use validated CSV values")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-directory", type=Path,
                        default=Path("/usr/share/fonts/truetype/dejavu"))
    args = parser.parse_args()
    rl_config.invariant = 1
    register_fonts(args.font_directory)
    data = read_results()
    retrospective = (ROOT / "retrospective.md").read_text(encoding="utf-8")
    poster = sections((ROOT / "poster.md").read_text(encoding="utf-8"))
    team = labeled(poster["Music Trend Insights for Radio Hosts"], "Team")
    build_report(retrospective, data, team)
    build_poster(poster, data, team)


if __name__ == "__main__":
    main()
