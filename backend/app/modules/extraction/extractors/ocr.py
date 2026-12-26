import shutil
from dataclasses import dataclass
from pathlib import Path

import pytesseract
from app.core.config import Settings
from app.modules.extraction.exceptions import ExtractionLimitError, OCRUnavailableError
from PIL import Image, ImageEnhance, ImageOps


@dataclass
class OCRPageResult:
    text: str
    mean_confidence: float | None
    warnings: list[str]


class OCRExtractor:
    """Configurable Tesseract OCR helper with Pillow preprocessing."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        elif shutil.which("tesseract") is None:
            default_win_cmd = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
            if default_win_cmd.is_file():
                pytesseract.pytesseract.tesseract_cmd = str(default_win_cmd)

    def ensure_available(self) -> None:
        if not self._settings.ocr_enabled:
            raise OCRUnavailableError("OCR is disabled by configuration (OCR_ENABLED=false).")
        cmd = self._settings.tesseract_cmd or pytesseract.pytesseract.tesseract_cmd
        if cmd and cmd != "tesseract":
            if not Path(cmd).is_file():
                raise OCRUnavailableError(f"Configured Tesseract executable not found at '{cmd}'.")
        elif shutil.which("tesseract") is None:
            raise OCRUnavailableError(
                "Tesseract OCR executable is not installed or not on PATH. "
                "Install Tesseract OCR and set TESSERACT_CMD if needed."
            )

    def preprocess_image(self, image: Image.Image) -> Image.Image:
        width, height = image.size
        if width * height > self._settings.max_image_pixels:
            raise ExtractionLimitError(
                f"Image pixel count ({width * height}) exceeds MAX_IMAGE_PIXELS ({self._settings.max_image_pixels})."
            )
        gray = ImageOps.grayscale(image)
        enhanced = ImageEnhance.Contrast(gray).enhance(1.5)
        return ImageOps.autocontrast(enhanced)

    def extract_text_from_image(self, image: Image.Image) -> OCRPageResult:
        self.ensure_available()
        processed = self.preprocess_image(image)
        warnings: list[str] = []
        try:
            data = pytesseract.image_to_data(
                processed,
                lang=self._settings.ocr_language,
                timeout=self._settings.extraction_timeout_seconds,
                output_type=pytesseract.Output.DICT,
            )
            text = pytesseract.image_to_string(
                processed,
                lang=self._settings.ocr_language,
                timeout=self._settings.extraction_timeout_seconds,
            )
        except pytesseract.TesseractNotFoundError as exc:
            raise OCRUnavailableError() from exc

        confs = [
            float(c)
            for c in data.get("conf", [])
            if str(c).strip() not in {"", "-1"} and str(c).lstrip("-").isdigit()
        ]
        mean_conf = round(sum(confs) / len(confs), 2) if confs else None
        if mean_conf is not None and mean_conf < self._settings.ocr_min_confidence:
            warnings.append(
                f"OCR mean confidence ({mean_conf}%) is below threshold ({self._settings.ocr_min_confidence}%)."
            )
        return OCRPageResult(text=text.strip(), mean_confidence=mean_conf, warnings=warnings)
