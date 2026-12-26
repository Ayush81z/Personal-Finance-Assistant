import io

import openpyxl


def build_text_pdf_bytes(pages_lines: list[list[str]]) -> bytes:
    """Build a valid multi-page digital PDF with embedded Helvetica text lines (no external deps)."""
    objects: list[bytes] = []

    # 1: Catalog, 2: Pages, 3: Font
    page_ids: list[int] = []
    content_ids: list[int] = []
    next_id = 4
    for _ in pages_lines:
        page_ids.append(next_id)
        content_ids.append(next_id + 1)
        next_id += 2

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    objects.append(
        f"2 0 obj << /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >> endobj\n".encode(
            "ascii"
        )
    )
    objects.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")

    for pid, cid, lines in zip(page_ids, content_ids, pages_lines, strict=True):
        objects.append(
            f"{pid} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >> endobj\n".encode(
                "ascii"
            )
        )
        stream_cmds = ["BT", "/F1 11 Tf", "50 740 Td", "14 TL"]
        for line in lines:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream_cmds.append(f"({escaped}) Tj T*")
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1", errors="replace")
        objects.append(
            f"{cid} 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream endobj\n"
        )

    header = b"%PDF-1.4\n"
    offsets: list[int] = []
    body = bytearray()
    pos = len(header)
    for obj in objects:
        offsets.append(pos)
        body.extend(obj)
        pos += len(obj)

    xref_pos = pos
    xref = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    ).encode("ascii")
    return header + bytes(body) + b"".join(xref) + trailer


def build_bank_csv_bytes() -> bytes:
    return (
        "Date,Narration,Ref No,Withdrawal,Deposit,Balance\n"
        "01/12/2026,Salary Credit FinTech Pvt Ltd,NEFT001,,1,65,000.00,2,15,000.00\n".replace(
            ",1,65,000.00,2,15,000.00", ',"1,65,000.00","2,15,000.00"'
        )
        + '05/12/2026,Apartment Rent,IMPS002,"38,000.00",,"1,77,000.00"\n'
        + '13/25/2026,Ambiguous Date Entry,REF003,"1,200.00",,"1,75,800.00"\n'
    ).encode("utf-8")


def build_multi_sheet_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Investments"
    ws1.append(
        [
            "Scheme Name",
            "ISIN",
            "Date",
            "Transaction Type",
            "Units",
            "NAV",
            "Market Value",
            "Acquisition Cost",
        ]
    )
    ws1.append(
        [
            "Nifty 50 Index Fund",
            "INF123K01012",
            "10/12/2026",
            "holding",
            "100.5",
            "205.00",
            "20,602.50",
            "18,000.00",
        ]
    )

    ws2 = wb.create_sheet("Summary")
    ws2.append(["Total", "=SUM(A1:A2)"])

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def build_credit_card_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CardTransactions"
    ws.append(["Date", "Merchant Description", "Amount", "DR/CR"])
    ws.append(["11/12/2026", "Amazon Retail India", "4,500.00", "DR"])
    ws.append(["15/12/2026", "Credit Card Payment Received", "12,000.00", "CR"])
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def build_loan_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "LoanSchedule"
    ws.append(["Repayment Date", "EMI Amount", "Principal", "Interest", "Outstanding Principal"])
    ws.append(["08/12/2026", "20,000.00", "15,000.00", "5,000.00", "7,40,000.00"])
    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def build_payslip_pdf_bytes() -> bytes:
    return build_text_pdf_bytes(
        [
            [
                "Payslip for December 2026",
                "Employer: FinTech Systems Pvt Ltd",
                "Employee Name: Synthetic User",
                "Employee ID: EMP9876",
                "Pay Period: Dec 2026",
                "Basic Salary: 80,000.00",
                "HRA: 32,000.00",
                "Special Allowance: 53,000.00",
                "Provident Fund: 9,600.00",
                "TDS: 22,000.00",
                "Gross Earnings: 1,65,000.00",
                "Total Deductions: 31,600.00",
                "Net Pay: 1,33,400.00",
            ]
        ]
    )


def build_tax_pdf_bytes() -> bytes:
    return build_text_pdf_bytes(
        [
            [
                "Form 16 Summary",
                "PAN: ABCDE1234F",
                "Financial Year: 2026-27",
                "Assessment Year: 2027-28",
                "Deductor: FinTech Systems Pvt Ltd",
                "Gross Income: 18,50,000.00",
                "Taxable Income: 16,25,000.00",
                "Reported TDS: 3,20,000.00",
            ]
        ]
    )


def build_minimal_png_bytes() -> bytes:
    buf = io.BytesIO()
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (600, 120), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((16, 24), "2026-12-10 SALARY CREDIT CR 50000.00", fill="black")
    img.save(buf, format="PNG")
    return buf.getvalue()
