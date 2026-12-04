from io import BytesIO
from datetime import datetime
import re
import pandas as pd
from PIL import Image
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

NUMBER_RE = re.compile(r"^\(?[-+]?₹?\s*[0-9][0-9,]*(?:\.[0-9]+)?%?\)?$")


def _safe_number(value):
    text = str(value).strip()
    if not NUMBER_RE.match(text) or text.endswith("%"):
        return value
    negative = text.startswith("(") and text.endswith(")")
    clean = text.replace("₹", "").replace(",", "").replace(" ", "").strip("()")
    try:
        number = float(clean)
        return -number if negative else number
    except ValueError:
        return value


def _title(ws, text, end_col=10):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=end_col)
    cell = ws.cell(1, 1, text)
    cell.font = Font(size=15, bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F4E78")
    cell.alignment = Alignment(horizontal="center")
    ws.row_dimensions[1].height = 25


def _build_replica_sheet(wb, page):
    ws = wb.create_sheet(f"P{page['page']:02d}_Replica")
    _title(ws, f"Page {page['page']} - Exact visual replica", 12)
    image = XLImage(BytesIO(page["image"]))
    image.width = min(1100, page["width"] * 0.55)
    image.height = image.width * page["height"] / page["width"]
    ws.add_image(image, "A3")
    for col in range(1, 13):
        ws.column_dimensions[get_column_letter(col)].width = 13
    ws.sheet_view.showGridLines = False


def _build_editable_sheet(wb, page):
    ws = wb.create_sheet(f"P{page['page']:02d}_Editable")
    _title(ws, f"Page {page['page']} - Editable reconstructed layout", 16)
    thin = Side(style="thin", color="B7B7B7")
    rows = page["rows"]
    max_segments = max([sum(1 for key in row if key.startswith("Column_") and not key.endswith("_X")) for row in rows] or [1])

    # Use up to 16 spatial columns. OCR segments are positioned by their normalized X coordinate.
    excel_cols = max(8, min(16, max_segments * 2))
    for col in range(1, excel_cols + 1):
        ws.column_dimensions[get_column_letter(col)].width = 15

    current_row = 3
    for source_row in rows:
        used = set()
        segment_numbers = sorted(
            int(key.split("_")[1]) for key in source_row
            if key.startswith("Column_") and not key.endswith("_X")
        )
        for segment in segment_numbers:
            text = source_row.get(f"Column_{segment}", "")
            x = source_row.get(f"Column_{segment}_X", 0)
            col = min(excel_cols, max(1, int(float(x) * excel_cols) + 1))
            while col in used and col < excel_cols:
                col += 1
            used.add(col)
            cell = ws.cell(current_row, col, _safe_number(text))
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = Border(bottom=thin)
            if isinstance(cell.value, (int, float)):
                cell.number_format = '#,##0.00;[Red](#,##0.00)'
                cell.alignment = Alignment(horizontal="right", vertical="top")
        if source_row.get("Review"):
            ws.cell(current_row, excel_cols + 1, "Review").fill = PatternFill("solid", fgColor="FFF2CC")
        current_row += 1

    ws.cell(2, 1, "Editable OCR reconstruction. Verify complex rows against the Replica sheet.")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=excel_cols)
    ws.cell(2, 1).font = Font(italic=True, color="666666")
    ws.freeze_panes = "A3"
    ws.sheet_view.showGridLines = False


def build_workbook(file_name, pages):
    wb = Workbook()
    wb.remove(wb.active)

    summary = wb.create_sheet("Document_Summary")
    summary.append(["Field", "Value"])
    summary.append(["File Name", file_name])
    summary.append(["Processed", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    summary.append(["Total Pages", len(pages)])
    summary.append(["Workbook Design", "Replica + editable extraction for every page"])
    summary.append(["Important", "Use replica sheets for visual verification and editable sheets for downstream processing."])
    for cell in summary[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    summary.column_dimensions["A"].width = 24
    summary.column_dimensions["B"].width = 85

    for page in pages:
        _build_replica_sheet(wb, page)
        _build_editable_sheet(wb, page)

    raw = wb.create_sheet("Raw_OCR")
    headers = ["page", "text", "confidence", "left", "top", "width", "height", "right", "bottom", "block", "paragraph", "line", "word"]
    raw.append(headers)
    for page in pages:
        for item in page["words"]:
            raw.append([item.get(header, "") for header in headers])
    for cell in raw[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    raw.freeze_panes = "A2"
    raw.auto_filter.ref = raw.dimensions
    for idx, width in enumerate([8, 32, 12, 10, 10, 10, 10, 10, 10, 10, 12, 10, 10], start=1):
        raw.column_dimensions[get_column_letter(idx)].width = width

    review = wb.create_sheet("Review_Required")
    review.append(["Page", "Row", "Average Confidence", "Extracted Content"])
    for page in pages:
        for row in page["rows"]:
            if row.get("Review"):
                content = " | ".join(str(row[k]) for k in row if k.startswith("Column_") and not k.endswith("_X"))
                review.append([page["page"], row.get("Row"), row.get("Average_Confidence"), content])
    for cell in review[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="C65911")
    review.column_dimensions["A"].width = 10
    review.column_dimensions["B"].width = 10
    review.column_dimensions["C"].width = 20
    review.column_dimensions["D"].width = 100

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()
