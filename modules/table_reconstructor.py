import re
from statistics import median

NUMBER_RE = re.compile(r"^\(?[-+]?₹?\s*[0-9][0-9,]*(?:\.[0-9]+)?%?\)?$")


def _cluster_lines(words):
    if not words:
        return []
    words = sorted(words, key=lambda x: (x["top"] + x["height"] / 2, x["left"]))
    median_height = median([max(1, w["height"]) for w in words])
    tolerance = max(8, median_height * 0.65)
    lines = []
    for word in words:
        center = word["top"] + word["height"] / 2
        target = None
        for line in reversed(lines[-5:]):
            if abs(center - line["center"]) <= tolerance:
                target = line
                break
        if target is None:
            target = {"center": center, "words": []}
            lines.append(target)
        target["words"].append(word)
        target["center"] = sum(w["top"] + w["height"] / 2 for w in target["words"]) / len(target["words"])
    return lines


def _join_segment(segment):
    return " ".join(item["text"] for item in sorted(segment, key=lambda x: x["left"])).strip()


def reconstruct_rows(words, page_width, page_height):
    lines = _cluster_lines(words)
    output = []
    for row_number, line in enumerate(lines, start=1):
        ordered = sorted(line["words"], key=lambda x: x["left"])
        if not ordered:
            continue
        median_char = median([max(4, w["width"] / max(len(w["text"]), 1)) for w in ordered])
        segments = []
        current = [ordered[0]]
        for previous, word in zip(ordered, ordered[1:]):
            gap = word["left"] - previous["right"]
            dynamic_gap = max(28, median_char * 4.5, previous["height"] * 1.7)
            if gap > dynamic_gap:
                segments.append(current)
                current = [word]
            else:
                current.append(word)
        segments.append(current)

        row = {
            "Row": row_number,
            "Y_Position": round(line["center"] / page_height, 5),
            "Review": "",
        }
        confidences = []
        for col_number, segment in enumerate(segments, start=1):
            text = _join_segment(segment)
            row[f"Column_{col_number}"] = text
            row[f"Column_{col_number}_X"] = round(min(x["left"] for x in segment) / page_width, 5)
            confidences.extend(x["confidence"] for x in segment)
        row["Average_Confidence"] = round(sum(confidences) / len(confidences), 2) if confidences else 0
        row["Review"] = "Review" if row["Average_Confidence"] < 70 else ""
        output.append(row)
    return output
