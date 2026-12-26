from app.core.exceptions import AppException
from fastapi import status


class ExtractionError(AppException):
    def __init__(
        self,
        message: str,
        *,
        code: str = "extraction_error",
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message=message, code=code, status_code=status_code)


class OCRUnavailableError(ExtractionError):
    def __init__(
        self,
        message: str = "OCR is required for this document, but Tesseract OCR is not available.",
    ) -> None:
        super().__init__(
            message,
            code="ocr_unavailable",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )


class ExtractionLimitError(ExtractionError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            code="extraction_limit_exceeded",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )


class ExtractionConflictError(ExtractionError):
    def __init__(self, message: str = "An extraction run is already in progress.") -> None:
        super().__init__(
            message,
            code="extraction_in_progress",
            status_code=status.HTTP_409_CONFLICT,
        )


class ExtractionTimeoutError(ExtractionError):
    def __init__(
        self, message: str = "Document extraction exceeded the configured timeout."
    ) -> None:
        super().__init__(
            message,
            code="extraction_timeout",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        )
