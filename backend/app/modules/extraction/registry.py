from app.modules.extraction.extractors.base import BaseExtractor, RawExtractionOutput
from app.modules.extraction.extractors.csv import CSVExtractor
from app.modules.extraction.extractors.excel import ExcelExtractor
from app.modules.extraction.extractors.image import ImageExtractor
from app.modules.extraction.extractors.pdf import PDFExtractor
from app.modules.extraction.parsers.bank_statement import BankStatementParser
from app.modules.extraction.parsers.base import (
    BaseFinancialParser,
    ParsedDocumentOutput,
    ParsedRecordItem,
)
from app.modules.extraction.parsers.credit_card_statement import CreditCardStatementParser
from app.modules.extraction.parsers.investment_statement import InvestmentStatementParser
from app.modules.extraction.parsers.loan_statement import LoanStatementParser
from app.modules.extraction.parsers.payslip import PayslipParser
from app.modules.extraction.parsers.tax_document import TaxDocumentParser


class GenericDocumentParser(BaseFinancialParser):
    parser_profile = "other_financial_document_v1"
    parser_version = "1.0.0"

    def parse(self, raw: RawExtractionOutput, document_category: str) -> ParsedDocumentOutput:
        records: list[ParsedRecordItem] = []
        for table in raw.tables:
            for row in table.rows:
                raw_dict = {
                    (
                        table.headers[i]
                        if i < len(table.headers) and table.headers[i]
                        else f"col_{i}"
                    ): val
                    for i, val in enumerate(row.cells)
                }
                records.append(
                    ParsedRecordItem(
                        record_type="generic_tabular_row",
                        raw_values=raw_dict,
                        candidate_values=raw_dict,
                        source_page=row.source_page,
                        source_row=row.source_row,
                        source_sheet=row.source_sheet,
                        quality_score=0.75,
                        quality_status="partially_extracted",
                    )
                )
        if not records and raw.pages_text:
            records.append(
                ParsedRecordItem(
                    record_type="generic_text_block",
                    raw_values={"text_preview": raw.pages_text[0][1][:1000]},
                    candidate_values={},
                    source_page=1,
                    review_required=True,
                    quality_score=0.5,
                    quality_status="review_required",
                )
            )
        return ParsedDocumentOutput(
            parser_profile=self.parser_profile,
            parser_version=self.parser_version,
            extraction_status="review_required"
            if not records or any(r.review_required for r in records)
            else "partially_extracted",
            document_metadata={},
            records=records,
            warnings=list(raw.warnings),
        )


_EXTRACTORS: dict[str, BaseExtractor] = {
    "pdf": PDFExtractor(),
    "csv": CSVExtractor(),
    "xlsx": ExcelExtractor(),
    "png": ImageExtractor(),
    "jpg": ImageExtractor(),
    "jpeg": ImageExtractor(),
}

_PARSERS: dict[str, BaseFinancialParser] = {
    "bank_statement": BankStatementParser(),
    "payslip": PayslipParser(),
    "investment_statement": InvestmentStatementParser(),
    "credit_card_statement": CreditCardStatementParser(),
    "loan_statement": LoanStatementParser(),
    "tax_document": TaxDocumentParser(),
    "other_financial_document": GenericDocumentParser(),
}


def get_extractor(file_extension: str) -> BaseExtractor:
    ext = file_extension.lower().lstrip(".")
    if ext not in _EXTRACTORS:
        raise KeyError(f"No extractor registered for '.{ext}'.")
    return _EXTRACTORS[ext]


def get_parser(document_category: str) -> BaseFinancialParser:
    cat = document_category.lower()
    return _PARSERS.get(cat, _PARSERS["other_financial_document"])


def detect_category_mismatch_warning(
    raw: RawExtractionOutput, selected_category: str
) -> str | None:
    text = "\n".join(t for _, t in raw.pages_text).lower()
    if not text:
        return None
    if selected_category == "bank_statement" and "payslip" in text and "net pay" in text:
        return "Document content contains payslip indicators while selected category is 'bank_statement'."
    if selected_category == "payslip" and "opening balance" in text and "closing balance" in text:
        return "Document content contains bank statement indicators while selected category is 'payslip'."
    return None
