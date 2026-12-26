import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class ParsedAmountResult:
    amount_str: str | None
    cr_dr: str | None  # "CR" | "DR" | None
    is_ambiguous: bool
    warning: str | None = None


_CURRENCY_RE = re.compile(r"(₹|rs\.?|inr|\$|€)", re.IGNORECASE)


def parse_financial_amount(raw: object) -> ParsedAmountResult:
    """Parse Indian-grouped or standard monetary strings into exact Decimal strings."""
    if raw is None:
        return ParsedAmountResult(None, None, False)
    if isinstance(raw, int | float | Decimal) and not isinstance(raw, bool):
        try:
            dec = Decimal(str(raw)).quantize(Decimal("0.01"))
            return ParsedAmountResult(f"{abs(dec):.2f}", "DR" if dec < 0 else None, False)
        except InvalidOperation:
            return ParsedAmountResult(None, None, True, f"Invalid numeric value '{raw}'.")

    text = str(raw).strip()
    if not text or text in {"-", "--", "NA", "N/A", "nil"}:
        return ParsedAmountResult(None, None, False)

    cr_dr: str | None = None
    upper = text.upper()
    if re.search(r"\bCR\b", upper):
        cr_dr = "CR"
        text = re.sub(r"\bCR\b", "", text, flags=re.IGNORECASE)
    elif re.search(r"\bDR\b", upper):
        cr_dr = "DR"
        text = re.sub(r"\bDR\b", "", text, flags=re.IGNORECASE)

    is_negative = False
    stripped = text.strip()
    if stripped.startswith("(") and stripped.endswith(")"):
        is_negative = True
        stripped = stripped[1:-1].strip()

    cleaned = _CURRENCY_RE.sub("", stripped).replace(",", "").replace(" ", "").strip()
    if cleaned.startswith("-"):
        is_negative = True
        cleaned = cleaned[1:]
    elif cleaned.startswith("+"):
        cleaned = cleaned[1:]

    if not cleaned:
        return ParsedAmountResult(None, cr_dr, False)

    try:
        dec = Decimal(cleaned).quantize(Decimal("0.01"))
    except InvalidOperation:
        return ParsedAmountResult(None, cr_dr, True, f"Unparseable amount '{raw}'.")

    if is_negative and cr_dr is None:
        cr_dr = "DR"

    return ParsedAmountResult(f"{abs(dec):.2f}", cr_dr, False)
