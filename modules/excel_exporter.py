from io import BytesIO
from datetime import datetime
import math, re
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter
from modules.financial_templates import STATEMENT_COLUMNS

NUMBER_RE = re.compile(r"^\(?[-+]?₹?\s*[0-9][0-9,]*(?:\.[0-9]+)?%?\)?$")


def _blank(value):
    if value is None: return True
    if isinstance(value, float) and math.isnan(value): return True
    return str(value).strip().lower() in {"", "none", "nan", "nat"}


def _clean_text(value):
    if _blank(value): return ""
    text = str(value).strip().replace("|", "").replace("$", "")
    text = re.sub(r"\s+", " ", text)
    return text


def _excel_value(value):
    text = _clean_text(value)
    if not text: return ""
    if text in {"-", "—"}: return 0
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
    cell.font = Font(size=14, bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F4E78")
    cell.alignment = Alignment(horizontal="center")
    ws.row_dimensions[1].height = 25


def _replica(wb, page):
    ws = wb.create_sheet(f"P{page['page']:02d}_Replica")
    _title(ws, f"Page {page['page']} - Exact PDF replica", 12)
    image = XLImage(BytesIO(page["image"]))
    image.width = min(1100, page["width"] * 0.55)
    image.height = image.width * page["height"] / page["width"]
    ws.add_image(image, "A3")
    ws.sheet_view.showGridLines = False


def _unique_sheet_name(wb, page_number, statement_type):
    base = f"P{page_number:02d}_{statement_type[:18]}"
    name, n = base, 2
    while name in wb.sheetnames:
        name = f"{base}_{n}"; n += 1
    return name


def _editable(wb, page):
    statement_type = page.get("statement_type", "generic")
    rows = page.get("rows") or []
    headers = STATEMENT_COLUMNS.get(statement_type)
    if not headers:
        max_cols = max([sum(1 for k in row if re.fullmatch(r"Column_\d+", str(k))) for row in rows] or [1])
        headers = [f"Column {i}" for i in range(1, max_cols + 1)]
    ws = wb.create_sheet(_unique_sheet_name(wb, page["page"], statement_type))
    _title(ws, f"Page {page['page']} - {statement_type.replace('_', ' ').title()}", len(headers))
    thin = Side(style="thin", color="808080")
    widths = {
        "balance_sheet": [34, 18, 34, 18],
        "profit_and_loss": [42, 18, 42, 18],
        "partners_capital": [34] + [17] * 9,
        "fixed_assets": [8, 28] + [17] * 8,
    }.get(statement_type, [22] * len(headers))
    for col, header in enumerate(headers, 1):
        cell = ws.cell(3, col, header)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4472C4")
        cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(col)].width = widths[col - 1]
    ws.row_dimensions[3].height = 36

    for r_idx, source in enumerate(rows, 4):
        for col in range(1, len(headers) + 1):
            value = _excel_value(source.get(f"Column_{col}"))
            cell = ws.cell(r_idx, col, value)
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
            cell.alignment = Alignment(vertical="top", wrap_text=True,
                                       horizontal="right" if isinstance(value, (int, float)) else "left")
            if isinstance(value, (int, float)):
                cell.number_format = '#,##,##0.00;[Red](#,##,##0.00);-'
        ws.row_dimensions[r_idx].height = 22

    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:{get_column_letter(len(headers))}{max(3, len(rows) + 3)}"
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape" if len(headers) > 4 else "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def build_workbook(file_name, pages):
    wb = Workbook(); wb.remove(wb.active)
    summary = wb.create_sheet("Document_Summary")
    summary.append(["Field", "Value"])
    summary.append(["File Name", file_name])
    summary.append(["Processed", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    summary.append(["Total Pages", len(pages)])
    summary.append(["Method", "Priority classification + statement-specific table boundaries"])
    for cell in summary[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="1F4E78")
    summary.column_dimensions["A"].width = 28; summary.column_dimensions["B"].width = 85

    for page in pages:
        _replica(wb, page)
        _editable(wb, page)

    raw = wb.create_sheet("Raw_OCR")
    headers = ["page", "text", "confidence", "left", "top", "width", "height", "right", "bottom", "block", "paragraph", "line", "word"]
    raw.append(headers)
    for page in pages:
        for item in page.get("words", []): raw.append([item.get(h, "") for h in headers])
    for cell in raw[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="1F4E78")
    raw.freeze_panes = "A2"; raw.auto_filter.ref = raw.dimensions

    output = BytesIO(); wb.save(output); output.seek(0); return output.getvalue()
