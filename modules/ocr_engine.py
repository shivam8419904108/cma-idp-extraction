import os
from pathlib import Path
import pytesseract
from pytesseract import Output

from modules.image_processor import preprocess_image


def configure_tesseract():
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
    raise FileNotFoundError("Tesseract OCR was not found on this Windows computer.")


configure_tesseract()


def page_ocr(rgb_array, page_number: int, psm: int = 3, min_confidence: int = 25):
    processed_image = preprocess_image(rgb_array)
    ocr_data = pytesseract.image_to_data(
        processed_image,
        lang="eng",
        config=f"--oem 3 --psm {psm} -c preserve_interword_spaces=1",
        output_type=Output.DICT,
    )
    records = []
    for index in range(len(ocr_data.get("text", []))):
        text = str(ocr_data["text"][index]).strip()
        try:
            confidence = float(ocr_data["conf"][index])
        except (TypeError, ValueError):
            confidence = -1
        if not text or confidence < min_confidence:
            continue
        left = int(ocr_data["left"][index])
        top = int(ocr_data["top"][index])
        width = int(ocr_data["width"][index])
        height = int(ocr_data["height"][index])
        records.append({
            "page": page_number,
            "text": text,
            "confidence": round(confidence, 2),
            "left": left,
            "top": top,
            "width": width,
            "height": height,
            "right": left + width,
            "bottom": top + height,
            "block": int(ocr_data["block_num"][index]),
            "paragraph": int(ocr_data["par_num"][index]),
            "line": int(ocr_data["line_num"][index]),
            "word": int(ocr_data["word_num"][index]),
        })
    return records


def extract_page_text(image_array, page_number: int):
    return page_ocr(image_array, page_number, psm=3, min_confidence=25)
