from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class ParsedDateResult:
    iso_date: str | None
    is_ambiguous: bool
    warning: str | None = None


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%d %B %Y",
    "%d-%B-%Y",
)


def parse_financial_date(raw: object, *, day_first: bool = True) -> ParsedDateResult:
    """Deterministically parse Indian/ISO financial dates without guessing invalid values."""
    if raw is None:
        return ParsedDateResult(None, False, "Missing date.")
    if isinstance(raw, datetime):
        return ParsedDateResult(raw.date().isoformat(), False)
    if isinstance(raw, date):
        return ParsedDateResult(raw.isoformat(), False)

    text = str(raw).strip()
    if not text:
        return ParsedDateResult(None, False, "Empty date.")

    # Handle explicit ambiguous US vs Indian slash format if day_first=False isn't set
    for fmt in _DATE_FORMATS:
        try:
            dt = datetime.strptime(text, fmt).date()
            if fmt in {"%d/%m/%y", "%d-%m-%y"} and dt.year < 2000:
                dt = dt.replace(year=dt.year + 100)
            return ParsedDateResult(dt.isoformat(), False)
        except ValueError:
            continue

    # Check MM/DD/YYYY only to flag ambiguity rather than silently swapping
    for us_fmt in ("%m/%d/%Y", "%m-%d-%Y"):
        try:
            datetime.strptime(text, us_fmt)
            return ParsedDateResult(
                None,
                True,
                f"Ambiguous date format '{text}' (expected DD/MM/YYYY or YYYY-MM-DD).",
            )
        except ValueError:
            continue

    return ParsedDateResult(None, True, f"Unrecognised date '{text}'.")
