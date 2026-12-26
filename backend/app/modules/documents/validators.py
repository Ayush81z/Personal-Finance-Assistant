import re
import zipfile
from pathlib import Path

from app.core.exceptions import InvalidRequestError

ALLOWED_DOCUMENT_CATEGORIES = frozenset(
    {
        "bank_statement",
        "payslip",
        "investment_statement",
        "credit_card_statement",
        "loan_statement",
        "tax_document",
        "other_financial_document",
    }
)

ALLOWED_MIME_BY_EXT: dict[str, set[str]] = {
    "pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    "csv": {
        "text/csv",
        "application/csv",
        "text/plain",
        "application/vnd.ms-excel",
        "application/octet-stream",
    },
    "xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    "png": {"image/png", "application/octet-stream"},
    "jpg": {"image/jpeg", "image/jpg", "application/octet-stream"},
    "jpeg": {"image/jpeg", "image/jpg", "application/octet-stream"},
}

CANONICAL_MIME_BY_EXT: dict[str, str] = {
    "pdf": "application/pdf",
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
}

MAX_XLSX_ENTRIES = 500
MAX_XLSX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_XLSX_COMPRESSION_RATIO = 100


def validate_document_category(category: str) -> str:
    cleaned = category.strip().lower()
    if cleaned not in ALLOWED_DOCUMENT_CATEGORIES:
        raise InvalidRequestError(
            "Unsupported document category. Allowed: "
            + ", ".join(sorted(ALLOWED_DOCUMENT_CATEGORIES))
        )
    return cleaned


def sanitise_original_filename(raw_filename: str | None) -> str:
    if not raw_filename or not raw_filename.strip():
        raise InvalidRequestError("Filename is required.")
    normalized = raw_filename.replace("\\", "/")
    basename = Path(normalized).name.strip()
    basename = re.sub(r"[\x00-\x1f\x7f]", "", basename)
    if not basename or basename in {".", ".."}:
        raise InvalidRequestError("Invalid filename.")
    if len(basename) > 255:
        raise InvalidRequestError("Filename exceeds maximum length of 255 characters.")
    return basename


def validate_extension(filename: str, allowed_extensions: list[str]) -> str:
    suffix = Path(filename).suffix.lower().lstrip(".")
    if not suffix or suffix not in allowed_extensions:
        raise InvalidRequestError(
            f"Unsupported file extension '.{suffix or 'none'}'. Allowed: {', '.join(allowed_extensions)}."
        )
    return suffix


def validate_declared_mime(ext: str, declared_mime: str | None) -> str:
    if not declared_mime:
        return CANONICAL_MIME_BY_EXT[ext]
    cleaned = declared_mime.split(";")[0].strip().lower()
    if cleaned and cleaned not in ALLOWED_MIME_BY_EXT.get(ext, set()):
        raise InvalidRequestError(f"Declared MIME type '{cleaned}' does not match '.{ext}'.")
    return CANONICAL_MIME_BY_EXT[ext]


def safe_content_disposition_filename(filename: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", filename).strip()
    return cleaned[:180] or "document"


def validate_file_signature_and_structure(file_path: Path, ext: str) -> None:
    """Inspect actual file magic bytes and structure (never trust browser MIME alone)."""
    if not file_path.is_file() or file_path.stat().st_size == 0:
        raise InvalidRequestError("Uploaded file is empty.")

    with file_path.open("rb") as f:
        header = f.read(64 * 1024)

    if ext == "pdf":
        if not header.startswith(b"%PDF-"):
            raise InvalidRequestError("Invalid PDF signature.")
        if b"/Encrypt" in header:
            raise InvalidRequestError(
                "Password-protected or encrypted PDF documents are not supported."
            )
        return

    if ext == "png":
        if not header.startswith(b"\x89PNG\r\n\x1a\n"):
            raise InvalidRequestError("Invalid PNG image signature.")
        return

    if ext in {"jpg", "jpeg"}:
        if not header.startswith(b"\xff\xd8\xff"):
            raise InvalidRequestError("Invalid JPEG image signature.")
        return

    if ext == "xlsx":
        if not header.startswith(b"PK\x03\x04"):
            raise InvalidRequestError("Invalid XLSX container signature.")
        _validate_xlsx_container(file_path)
        return

    if ext == "csv":
        if b"\x00" in header:
            raise InvalidRequestError("CSV file contains invalid binary null bytes.")
        try:
            text = header.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = header.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise InvalidRequestError(
                    "CSV file encoding is not valid UTF-8 or Latin-1."
                ) from exc
        if not any(line.strip() for line in text.splitlines()):
            raise InvalidRequestError("CSV file contains no readable text rows.")
        return


def _validate_xlsx_container(file_path: Path) -> None:
    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            infos = zf.infolist()
            if len(infos) == 0 or len(infos) > MAX_XLSX_ENTRIES:
                raise InvalidRequestError("XLSX archive entry count is invalid or exceeds limits.")

            total_uncompressed = 0
            names: set[str] = set()
            for info in infos:
                name = info.filename.replace("\\", "/")
                if name.startswith("/") or ".." in Path(name).parts:
                    raise InvalidRequestError("XLSX archive contains unsafe path entries.")
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                    raise InvalidRequestError("XLSX uncompressed size exceeds safety limit.")
                if (
                    info.compress_size > 0
                    and (info.file_size / info.compress_size) > MAX_XLSX_COMPRESSION_RATIO
                ):
                    raise InvalidRequestError("XLSX compression ratio exceeds safety limit.")
                names.add(name)

            if "[Content_Types].xml" not in names or not any(n.startswith("xl/") for n in names):
                raise InvalidRequestError("File is not a valid XLSX spreadsheet.")
    except zipfile.BadZipFile as exc:
        raise InvalidRequestError("Corrupted or invalid XLSX archive.") from exc
