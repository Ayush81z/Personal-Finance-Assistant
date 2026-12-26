from pathlib import Path

from app.core.config import Settings
from app.modules.extraction.extractors.base import BaseExtractor, RawExtractionOutput
from app.modules.extraction.extractors.ocr import OCRExtractor
from PIL import Image


class ImageExtractor(BaseExtractor):
    extractor_version = "1.0.0"

    def extract(self, file_path: Path, settings: Settings) -> RawExtractionOutput:
        ocr = OCRExtractor(settings)
        ocr.ensure_available()
        with Image.open(file_path) as img:
            res = ocr.extract_text_from_image(img)

        return RawExtractionOutput(
            file_format=file_path.suffix.lower().lstrip("."),
            extraction_method="tesseract_ocr",
            extractor_version=self.extractor_version,
            pages_text=[(1, res.text)],
            tables=[],
            warnings=res.warnings,
            ocr_confidences=[res.mean_confidence] if res.mean_confidence is not None else [],
        )
