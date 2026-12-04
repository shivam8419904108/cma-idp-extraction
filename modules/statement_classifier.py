import re


def _normalise(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def classify_page(words):
    """Classify by high-specificity phrases first to avoid Balance Sheet footer false matches."""
    text = _normalise(" ".join(str(w.get("text", "")) for w in words))

    # Priority is essential: P&L and schedules contain the phrase 'Balance Sheet' in the footer.
    if any(key in text for key in (
        "profit and loss account", "net profit before tax", "professional fees"
    )):
        return "profit_and_loss"
    if any(key in text for key in (
        "partners capital account", "opening balance as on", "total credits", "total debits"
    )):
        return "partners_capital"
    if any(key in text for key in (
        "fixed assets as on", "opening wdv", "closing wdv", "depreciation amount"
    )):
        return "fixed_assets"
    if "balance sheet" in text or ("liabilities" in text and "assets" in text):
        return "balance_sheet"
    return "generic"
