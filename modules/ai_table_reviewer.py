import json
import os
import socket
import time
import urllib.error
import urllib.request

DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
DEFAULT_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
DEFAULT_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "600"))
MAX_ROWS_PER_BATCH = int(os.getenv("OLLAMA_BATCH_ROWS", "12"))

SCHEMAS = {
    "balance_sheet": ["Liabilities", "Liability Amount", "Assets", "Asset Amount"],
    "profit_and_loss": ["Debit Particulars", "Debit Amount", "Credit Particulars", "Credit Amount"],
    "partners_capital": ["Particulars", "Prem Chand Jain", "Rashmi Lunawat", "Sulbha Jain", "Rakhi Jain", "Gagan Khatri", "Seemit Jain", "Rishab Mittal", "Simran Khanuja", "TOTAL"],
    "fixed_assets": ["S.No.", "Particulars", "Opening WDV", "Addition >180 Days", "Addition <180 Days", "Write off / Sold", "Total", "Rate", "Depreciation Amount", "Closing WDV"],
}


def ollama_available(base_url=DEFAULT_URL, timeout=5):
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/api/tags", timeout=timeout) as response:
            return response.status == 200
    except Exception:
        return False


def warm_up_model(model=DEFAULT_MODEL, base_url=DEFAULT_URL, timeout=DEFAULT_TIMEOUT):
    """Load the model before document review. Keeps it resident for 30 minutes."""
    payload = json.dumps({
        "model": model,
        "prompt": "Reply with OK only.",
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0, "num_predict": 8, "num_ctx": 4096},
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.status == 200


def _prompt(statement_type, rows):
    schema = SCHEMAS[statement_type]
    return f"""Repair OCR rows from a financial statement. Return JSON only as {{"rows": [...]}}.
Statement: {statement_type}
Columns: {json.dumps(schema)}
Rules:
- Never invent, calculate, estimate, or alter a financial figure.
- Preserve every amount exactly as supplied.
- Move content only when the OCR column is clearly wrong.
- Keep missing values blank.
- Remove OCR debris such as |, $, {{, }} and duplicated table headers.
- Exclude titles, PAN, signatures, UDIN, auditor details and footers.
- In Profit and Loss, To is debit and By is credit.
- Include ai_confidence from 0 to 100 and ai_reason for each row.
Input rows:
{json.dumps(rows, ensure_ascii=False, separators=(',', ':'))}
"""


def _request_batch(statement_type, rows, model, base_url, timeout):
    payload = json.dumps({
        "model": model,
        "prompt": _prompt(statement_type, rows),
        "stream": False,
        "format": "json",
        "keep_alive": "30m",
        "options": {
            "temperature": 0,
            "num_ctx": 8192,
            "num_predict": 4096,
        },
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        outer = json.loads(response.read().decode("utf-8"))
    result = json.loads(outer.get("response", "{}"))
    return result.get("rows", [])


def review_rows(statement_type, rows, model=DEFAULT_MODEL, base_url=DEFAULT_URL,
                timeout=DEFAULT_TIMEOUT, batch_size=MAX_ROWS_PER_BATCH,
                progress_callback=None):
    schema = SCHEMAS.get(statement_type)
    if not schema or not rows:
        return rows

    compact = [
        {schema[i - 1]: row.get(f"Column_{i}", "") for i in range(1, len(schema) + 1)}
        for row in rows
    ]
    reviewed_all = []
    total_batches = (len(compact) + batch_size - 1) // batch_size

    for batch_no, start in enumerate(range(0, len(compact), batch_size), start=1):
        batch = compact[start:start + batch_size]
        if progress_callback:
            progress_callback(batch_no, total_batches)
        last_error = None
        for attempt in range(2):
            try:
                reviewed = _request_batch(statement_type, batch, model, base_url, timeout)
                if reviewed:
                    reviewed_all.extend(reviewed)
                else:
                    reviewed_all.extend(batch)
                last_error = None
                break
            except (TimeoutError, socket.timeout, urllib.error.URLError, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(3)
        if last_error is not None:
            # Never crash the whole extraction. Keep deterministic OCR rows for this batch.
            reviewed_all.extend(batch)

    output = []
    for idx, item in enumerate(reviewed_all, start=1):
        row = {"Row": idx}
        for col, header in enumerate(schema, start=1):
            row[f"Column_{col}"] = item.get(header, "")
        row["AI_Confidence"] = item.get("ai_confidence", "")
        row["AI_Reason"] = item.get("ai_reason", "AI unavailable for this batch; deterministic OCR retained")
        confidence = row["AI_Confidence"]
        row["Review"] = "Review" if not isinstance(confidence, (int, float)) or confidence < 85 else ""
        output.append(row)
    return output
