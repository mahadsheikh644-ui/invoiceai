"""Turns extracted invoices into rows, an Excel workbook and CSV."""

import csv
import io

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app.schema import Invoice

INVOICE_COLUMNS = ["File", "Type", "Vendor", "Vendor tax ID", "Customer", "Invoice no.", "Date",
                   "Due date", "Currency", "Subtotal", "Tax", "Total", "Lines", "Warnings"]
LINE_COLUMNS = ["File", "Invoice no.", "Vendor", "Description", "Quantity", "Unit price", "Amount"]


def invoice_row(filename: str, inv: Invoice, warnings: list[str]) -> list:
    return [filename, inv.document_type, inv.vendor_name, inv.vendor_tax_id, inv.customer_name,
            inv.invoice_number, inv.invoice_date, inv.due_date, inv.currency, inv.subtotal, inv.tax,
            inv.total, len(inv.line_items), " ".join(warnings)]


def line_rows(filename: str, inv: Invoice) -> list[list]:
    return [[filename, inv.invoice_number, inv.vendor_name, item.description, item.quantity,
             item.unit_price, item.amount] for item in inv.line_items]


def to_excel(docs: list[tuple[str, Invoice, list[str]]]) -> bytes:
    book = Workbook()
    summary = book.active
    summary.title = "Invoices"
    lines = book.create_sheet("Line items")
    _fill(summary, INVOICE_COLUMNS, [invoice_row(*doc) for doc in docs], money_from=10, money_to=12)
    _fill(lines, LINE_COLUMNS, [row for name, inv, _ in docs for row in line_rows(name, inv)],
          money_from=6, money_to=7)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def to_csv(docs: list[tuple[str, Invoice, list[str]]]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(INVOICE_COLUMNS)
    writer.writerows(invoice_row(*doc) for doc in docs)
    return out.getvalue().encode("utf-8-sig")  # the BOM makes Excel open it as UTF-8


def _fill(sheet, columns, rows, money_from, money_to):
    sheet.append(columns)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
    for row in sheet.iter_rows(min_row=2, min_col=money_from, max_col=money_to):
        for cell in row:
            cell.number_format = "#,##0.00"
    for index, name in enumerate(columns, 1):
        width = max([len(name)] + [len(str(r[index - 1] or "")) for r in rows])
        sheet.column_dimensions[get_column_letter(index)].width = min(width + 2, 50)
    sheet.freeze_panes = "A2"
