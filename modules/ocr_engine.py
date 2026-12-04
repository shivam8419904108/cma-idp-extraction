import os
from pathlib import Path
import pytesseract
from pytesseract import Output
from modules.image_processor import preprocess_for_ocr


def _configure_windows_tesseract():
    if os.name != "nt":
        return
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Tesseract-OCR" / "tesseract.exe",
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    ]
    for candidate in candidates:
        if candidate.exists():
            pytesseract.pytesseract.tesseract_cmd = str(candidate)
            return


_configure_windows_tesseract()


def page_ocr(rgb_array, page_number: int, psm: int = 3, min_confidence: int = 25):
    processed = preprocess_for_ocr(rgb_array)
    data = pytesseract.image_to_data(
        processed,
        lang="eng",
        config=f"--oem 3 --psm {psm} -c preserve_interword_spaces=1",
        output_type=Output.DICT,
    )
    words = []
    count = len(data.get("text", []))
    for index in range(count):
        text = str(data["text"][index]).strip()
        try:
            confidence = float(data["conf"][index])
        except (TypeError, ValueError):
            confidence = -1
        if not text or confidence < min_confidence:
            continue
        x = int(data["left"][index])
        y = int(data["top"][index])
        w = int(data["width"][index])
        h = int(data["height"][index])
        words.append({
            "page": page_number,
            "text": text,
            "confidence": round(confidence, 2),
            "left": x,
            "top": y,
            "width": w,
            "height": h,
            "right": x + w,
            "bottom": y + h,
            "block": int(data["block_num"][index]),
            "paragraph": int(data["par_num"][index]),
            "line": int(data["line_num"][index]),
            "word": int(data["word_num"][index]),
        })
    return words
