from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Font
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus import Image as ReportImage

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus" / "generated"
CORPUS.mkdir(parents=True, exist_ok=True)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    path = Path("/System/Library/Fonts/Helvetica.ttc")
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default()


def pdf_simple(path: Path) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    styles = getSampleStyleSheet()
    doc.build(
        [
            Paragraph("Synthetic network brief / Note réseau synthétique", styles["Title"]),
            Paragraph("Benchmark marker: SIMPLE-001", styles["Heading2"]),
            Paragraph("English text: The access switch has 24 ports and supports 1 Gbps links.", styles["BodyText"]),
            Paragraph(
                "Texte français : le scénario contient une valeur synthétique et vérifiable.", styles["BodyText"]
            ),
        ]
    )


def pdf_multicolumn(path: Path) -> None:
    styles = getSampleStyleSheet()
    left = Frame(18 * mm, 18 * mm, 82 * mm, 260 * mm, id="left")
    right = Frame(110 * mm, 18 * mm, 82 * mm, 260 * mm, id="right")
    template = PageTemplate(id="two-columns", frames=[left, right])
    doc = BaseDocTemplate(str(path), pagesize=A4, pageTemplates=[template])
    story = [Paragraph("Synthetic two-column / Deux colonnes", styles["Title"])]
    for index in range(1, 9):
        story.append(
            Paragraph(
                f"Column marker COL-{index:02d}: paragraph {index} contains stable benchmark text.", styles["BodyText"]
            )
        )
        story.append(Spacer(1, 6))
    doc.build(story)


def pdf_table(path: Path, merged: bool = False) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4))
    data = [
        ["Marker", "Equipment", "Quantity", "Unit", "Throughput"],
        ["TAB-001", "Synthetic switch", "24", "ports", "1 Gbps"],
        ["TAB-002", "Synthetic camera", "8", "MP", "25 fps"],
        ["TAB-003", "Synthetic UPS", "1500", "W", "230 V"],
    ]
    if merged:
        data[0] = ["MERGED-TABLE-001", "Equipment", "Quantity", "Unit", "Throughput"]
    table = Table(data, colWidths=[45 * mm, 55 * mm, 30 * mm, 30 * mm, 45 * mm], repeatRows=1)
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9eaf7")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    if merged:
        commands.append(("SPAN", (0, 0), (1, 0)))
    table.setStyle(TableStyle(commands))
    doc.build(
        [Paragraph("Synthetic technical table / Tableau technique synthétique", getSampleStyleSheet()["Title"]), table]
    )


def pdf_scanned(path: Path) -> None:
    image_path = CORPUS / "scanned_page.png"
    image = Image.new("RGB", (1600, 1000), "white")
    draw = ImageDraw.Draw(image)
    draw.text(
        (80, 100),
        "SCAN-001  Synthetic scanned page",
        fill="black",
        font=_font(48),
    )
    draw.text(
        (80, 220),
        "Français : caméra IP, 8 MP, 25 images par seconde.",
        fill="black",
        font=_font(42),
    )
    image.save(image_path, dpi=(200, 200))
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    doc.build([ReportImage(str(image_path), width=170 * mm, height=106 * mm)])


def pdf_diagram(path: Path) -> None:
    image_path = CORPUS / "diagram_source.png"
    image = Image.new("RGB", (1400, 800), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((80, 280, 340, 500), outline="black", width=5)
    draw.rectangle((540, 280, 800, 500), outline="black", width=5)
    draw.rectangle((1000, 280, 1260, 500), outline="black", width=5)
    draw.line((340, 390, 540, 390), fill="black", width=6)
    draw.line((800, 390, 1000, 390), fill="black", width=6)
    font = _font(42)
    draw.text((130, 360), "CLIENT", fill="black", font=font)
    draw.text((585, 360), "SWITCH", fill="black", font=font)
    draw.text((1040, 360), "CAMERA", fill="black", font=font)
    image.save(image_path)
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    doc.build(
        [
            Paragraph("Synthetic topology diagram", getSampleStyleSheet()["Title"]),
            ReportImage(str(image_path), width=175 * mm, height=100 * mm),
        ]
    )


def long_pdf(path: Path) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    for page in range(1, 41):
        story.extend(
            [
                Paragraph(f"LONG-PAGE-{page:03d} / Page {page}", styles["Heading1"]),
                Paragraph(
                    "This is synthetic benchmark prose. It intentionally repeats a stable marker so page coverage and "
                    "ordering can be checked without confidential data.",
                    styles["BodyText"],
                ),
                Spacer(1, 180 * mm),
            ]
        )
        if page != 40:
            story.append(PageBreak())
    doc.build(story)


def docx_sample(path: Path) -> None:
    doc = Document()
    doc.core_properties.title = "Synthetic DOCX benchmark"
    doc.add_heading("Synthetic DOCX / Document synthétique", level=1)
    doc.add_paragraph("DOCX-001 — English and français benchmark content.")
    table = doc.add_table(rows=1, cols=3)
    for cell, value in zip(table.rows[0].cells, ["Marker", "Value", "Unit"], strict=False):
        cell.text = value
    for row in [("DOCX-TAB-1", "24", "ports"), ("DOCX-TAB-2", "8", "MP")]:
        cells = table.add_row().cells
        for cell, value in zip(cells, row, strict=False):
            cell.text = value
    doc.save(path)


def xlsx_sample(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "BOQ"
    sheet.append(["Marker", "Equipment", "Quantity", "Unit"])
    sheet.append(["XLSX-001", "Synthetic switch", 24, "ports"])
    sheet.append(["XLSX-002", "Synthetic UPS", 1500, "W"])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    second = workbook.create_sheet("Merged")
    second.merge_cells("A1:C1")
    second["A1"] = "XLSX-MERGED-001"
    second.append(["French", "Français", "English"])
    second.append(["Caméra", "8 MP", "8 MP camera"])
    workbook.save(path)


def image_sample(path: Path) -> None:
    image = Image.new("RGB", (1000, 600), "white")
    draw = ImageDraw.Draw(image)
    font = _font(42)
    draw.text((80, 100), "PNG-001 Synthetic image", fill="black", font=font)
    draw.text((80, 190), "Réseau / Network", fill="black", font=font)
    draw.rectangle((100, 330, 350, 480), outline="black", width=5)
    draw.rectangle((600, 330, 850, 480), outline="black", width=5)
    draw.line((350, 405, 600, 405), fill="black", width=6)
    image.save(path)


def main() -> None:
    pdf_simple(CORPUS / "01_simple_native.pdf")
    pdf_multicolumn(CORPUS / "02_multicolumn.pdf")
    pdf_table(CORPUS / "03_datasheet_table.pdf")
    pdf_table(CORPUS / "04_merged_cells.pdf", merged=True)
    pdf_scanned(CORPUS / "05_scanned.pdf")
    pdf_diagram(CORPUS / "06_diagram.pdf")
    long_pdf(CORPUS / "07_long_40_pages.pdf")
    docx_sample(CORPUS / "08_sample.docx")
    xlsx_sample(CORPUS / "09_sample.xlsx")
    image_sample(CORPUS / "10_sample.png")
    expected = {
        "01_simple_native.pdf": {"markers": ["SIMPLE-001"], "language": "en-fr"},
        "02_multicolumn.pdf": {"markers": ["COL-01", "COL-08"]},
        "03_datasheet_table.pdf": {
            "markers": ["TAB-001", "TAB-002", "TAB-003"],
            "values": ["24", "8", "1500", "1 Gbps", "25 fps", "230 V"],
        },
        "04_merged_cells.pdf": {"markers": ["MERGED-TABLE-001"]},
        "05_scanned.pdf": {"markers": ["SCAN-001", "8 MP", "25"]},
        "06_diagram.pdf": {"markers": ["CLIENT", "SWITCH", "CAMERA"]},
        "07_long_40_pages.pdf": {"markers": ["LONG-PAGE-001", "LONG-PAGE-040"], "pages": 40},
        "08_sample.docx": {"markers": ["DOCX-001", "DOCX-TAB-1"]},
        "09_sample.xlsx": {"markers": ["XLSX-001", "XLSX-MERGED-001"]},
        "10_sample.png": {"markers": ["PNG-001", "Network"]},
    }
    (CORPUS.parent / "expected.json").write_text(json.dumps(expected, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"generated={len(expected)} corpus documents at {CORPUS}")


if __name__ == "__main__":
    main()
