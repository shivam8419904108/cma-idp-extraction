import re
from statistics import median
from modules.financial_templates import COLUMN_BOUNDARIES

AMOUNT_RE = re.compile(r"^\(?[-+]?₹?\s*[0-9][0-9,]*(?:\.[0-9]+)?%?\)?$")


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _lines(words):
    if not words:
        return []
    ordered = sorted(words, key=lambda w: (w["top"] + w["height"] / 2, w["left"]))
    med_h = median([max(1, w["height"]) for w in ordered])
    tolerance = max(7, med_h * 0.55)
    lines = []
    for word in ordered:
        center = word["top"] + word["height"] / 2
        target = None
        for line in reversed(lines[-8:]):
            if abs(center - line["center"]) <= tolerance:
                target = line
                break
        if target is None:
            target = {"center": center, "words": []}
            lines.append(target)
        target["words"].append(word)
        target["center"] = sum(w["top"] + w["height"] / 2 for w in target["words"]) / len(target["words"])
    return lines


def _text(items):
    return " ".join(w["text"] for w in sorted(items, key=lambda w: w["left"])).strip()


def _conf(items):
    return round(sum(w["confidence"] for w in items) / len(items), 2) if items else 0


def _table_limits(lines, statement_type, page_height):
    """Use statement-specific header/footer markers; fall back to safe page percentages."""
    texts = [_norm(_text(line["words"])) for line in lines]
    starts = {
        "balance_sheet": ("liabilities", "capital account"),
        "profit_and_loss": ("particulars amount", "discount given"),
        "partners_capital": ("particulars", "opening balance"),
        "fixed_assets": ("s no particulars", "opening wdv", "ac"),
    }
    ends = ("schedules referred", "as per our report", "for shiva likhdhari")
    start = None
    for marker in starts.get(statement_type, ()):
        for i, text in enumerate(texts):
            if marker in text:
                start = max(0, i - (1 if statement_type in {"partners_capital", "fixed_assets"} else 0))
                break
        if start is not None:
            break
    if start is None:
        start = next((i for i, line in enumerate(lines) if line["center"] / page_height > 0.12), 0)

    end = len(lines)
    for i in range(start + 1, len(lines)):
        if any(marker in texts[i] for marker in ends):
            end = i
            break
    if end == len(lines):
        end = next((i for i, line in enumerate(lines) if i > start and line["center"] / page_height > 0.78), len(lines))
    return start, end


def _assign_cell(word, boundaries, page_width):
    center = (word["left"] + word["right"]) / 2 / max(page_width, 1)
    for i in range(len(boundaries) - 1):
        if boundaries[i] <= center < boundaries[i + 1]:
            return i
    return len(boundaries) - 2


def reconstruct_statement(words, statement_type, page_width, page_height):
    lines = _lines(words)
    if statement_type == "generic":
        return reconstruct_generic(words, page_width, page_height)

    boundaries = COLUMN_BOUNDARIES[statement_type]
    start, end = _table_limits(lines, statement_type, page_height)
    rows = []
    row_number = 0
    for line in lines[start:end]:
        cells = [[] for _ in range(len(boundaries) - 1)]
        for word in line["words"]:
            cells[_assign_cell(word, boundaries, page_width)].append(word)
        values = [_text(cell) for cell in cells]
        if not any(values):
            continue
        # Drop title/header fragments. Excel headers are generated separately.
        joined = _norm(" ".join(values))
        title_phrases = (
            "prem chand jain company", "partnership pan", "balance sheet",
            "profit and loss account", "partners capital account",
            "for the year ending", "as at march", "schedule a", "schedule b fixed assets",
            "amount in rs"
        )
        if any(phrase in joined for phrase in title_phrases) and not any(AMOUNT_RE.match(v.replace("|", "").strip()) for v in values):
            continue
        row_number += 1
        all_words = [w for cell in cells for w in cell]
        row = {"Row": row_number, "Average_Confidence": _conf(all_words)}
        for col, value in enumerate(values, 1):
            row[f"Column_{col}"] = value
        row["Review"] = "Review" if row["Average_Confidence"] < 70 else ""
        rows.append(row)
    return rows


def reconstruct_generic(words, page_width, page_height):
    rows = []
    for idx, line in enumerate(_lines(words), 1):
        ordered = sorted(line["words"], key=lambda w: w["left"])
        if not ordered:
            continue
        char = median([max(4, w["width"] / max(len(w["text"]), 1)) for w in ordered])
        segments, current = [], [ordered[0]]
        for previous, word in zip(ordered, ordered[1:]):
            if word["left"] - previous["right"] > max(28, char * 4.5, previous["height"] * 1.7):
                segments.append(current); current = [word]
            else:
                current.append(word)
        segments.append(current)
        row = {"Row": idx, "Average_Confidence": _conf(ordered)}
        for col, segment in enumerate(segments, 1):
            row[f"Column_{col}"] = _text(segment)
        row["Review"] = "Review" if row["Average_Confidence"] < 70 else ""
        rows.append(row)
    return rows


def reconstruct_rows(words, page_width, page_height):
    return reconstruct_generic(words, page_width, page_height)
