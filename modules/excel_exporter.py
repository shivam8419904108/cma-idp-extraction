from io import BytesIO
from datetime import datetime
import math
import re
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

NUMBER_RE = re.compile(r"^\(?[-+]?₹?\s*[0-9][0-9,]*(?:\.[0-9]+)?%?\)?$")


def _blank(value):
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return str(value).strip().lower() in {"", "none", "nan", "nat"}


def _float_or_default(value, default=0.0):
    if _blank(value):
        return default
    try:
        result = float(value)
        return default if math.isnan(result) or math.isinf(result) else result
    except (TypeError, ValueError):
        return default


def _safe_number(value):
    if _blank(value):
        return ""
    text = str(value).strip()
    if not NUMBER_RE.match(text) or text.endswith("%"):
        return text
    negative = text.startswith("(") and text.endswith(")")
    clean = text.replace("₹", "").replace(",", "").replace(" ", "").strip("()")
    try:
        number = float(clean)
        return -number if negative else number
    except ValueError:
        return text


def _title(ws, text, end_col):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=end_col)
    cell = ws.cell(1, 1, text)
    cell.font = Font(size=15, bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F4E78")
    cell.alignment = Alignment(horizontal="center")
    ws.row_dimensions[1].height = 25


def _replica_sheet(wb, page):
    ws = wb.create_sheet(f"P{page['page']:02d}_Replica")
    _title(ws, f"Page {page['page']} - Exact PDF replica", 12)
    image = XLImage(BytesIO(page["image"]))
    image.width = min(1100, page["width"] * 0.55)
    image.height = image.width * page["height"] / page["width"]
    ws.add_image(image, "A3")
    for col in range(1, 13):
        ws.column_dimensions[get_column_letter(col)].width = 13
    ws.sheet_view.showGridLines = False


def _editable_sheet(wb, page):
    ws = wb.create_sheet(f"P{page['page']:02d}_Editable")
    rows = page.get("rows") or []
    excel_cols = 20
    _title(ws, f"Page {page['page']} - Editable positioned extraction", excel_cols)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=excel_cols)
    ws.cell(2, 1, "OCR coordinate reconstruction. Compare with the matching Replica sheet before CMA calculation.")
    ws.cell(2, 1).font = Font(italic=True, color="666666")
    thin = Side(style="thin", color="D9D9D9")
    for col in range(1, excel_cols + 1):
        ws.column_dimensions[get_column_letter(col)].width = 11

    row_no = 3
    for source_row in rows:
        segments = []
        for key in source_row:
            match = re.fullmatch(r"Column_(\d+)", str(key))
            if match and not _blank(source_row.get(key)):
                segments.append(int(match.group(1)))
        for segment in sorted(set(segments)):
            text = source_row.get(f"Column_{segment}")
            x = _float_or_default(source_row.get(f"Column_{segment}_X"), 0.0)
            x = min(1.0, max(0.0, x))
            col = min(excel_cols, max(1, int(x * excel_cols) + 1))
            while not _blank(ws.cell(row_no, col).value) and col < excel_cols:
                col += 1
            cell = ws.cell(row_no, col, _safe_number(text))
            cell.border = Border(bottom=thin)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(cell.value, (int, float)):
                cell.number_format = '#,##0.00;[Red](#,##0.00)'
                cell.alignment = Alignment(horizontal="right", vertical="top")
        row_no += 1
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
    summary.append(["Replica Sheets", "Exact page image, same as PDF"])
    summary.append(["Editable Sheets", "Positioned OCR cells; human verification required"])
    for cell in summary[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    summary.column_dimensions["A"].width = 24
    summary.column_dimensions["B"].width = 80

    for page in pages:
        _replica_sheet(wb, page)
        _editable_sheet(wb, page)

    raw = wb.create_sheet("Raw_OCR")
    headers = ["page", "text", "confidence", "left", "top", "width", "height", "right", "bottom", "block", "paragraph", "line", "word"]
    raw.append(headers)
    for page in pages:
        for item in page.get("words", []):
            raw.append([item.get(header, "") for header in headers])
    for cell in raw[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    raw.freeze_panes = "A2"
    raw.auto_filter.ref = raw.dimensions

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()
