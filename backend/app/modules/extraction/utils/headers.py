import re

BANK_HEADER_ALIASES: dict[str, set[str]] = {
    "transaction_date": {"date", "txn date", "transaction date", "trans date", "posting date"},
    "value_date": {"value date", "val date", "value dt"},
    "description": {
        "description",
        "narration",
        "particulars",
        "details",
        "transaction details",
        "remarks",
        "merchant",
        "merchant description",
    },
    "reference": {
        "reference",
        "ref no",
        "reference number",
        "utr",
        "chq no",
        "cheque no",
        "cheque number",
        "chq./ref.no.",
        "ref/cheque no",
    },
    "debit": {"debit", "withdrawal", "withdrawal amt", "withdrawal amt.", "dr", "debit amount"},
    "credit": {"credit", "deposit", "deposit amt", "deposit amt.", "cr", "credit amount"},
    "amount": {"amount", "txn amount", "transaction amount"},
    "balance": {"balance", "closing balance", "running balance", "available balance"},
    "dr_cr": {"dr/cr", "cr/dr", "type", "d/c"},
}


def normalise_header(raw: object) -> str:
    text = str(raw or "").strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def map_headers(
    headers: list[str], alias_table: dict[str, set[str]] = BANK_HEADER_ALIASES
) -> tuple[dict[str, int], list[str]]:
    """Map header list to canonical field indices and return unmapped headers."""
    mapped: dict[str, int] = {}
    unmapped: list[str] = []
    for idx, raw in enumerate(headers):
        norm = normalise_header(raw)
        if not norm:
            continue
        matched_field: str | None = None
        for canonical, aliases in alias_table.items():
            if norm in aliases and canonical not in mapped:
                matched_field = canonical
                break
        if matched_field:
            mapped[matched_field] = idx
        else:
            unmapped.append(str(raw).strip())
    return mapped, unmapped
