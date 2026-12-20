import io
import math

from openpyxl import load_workbook

from app.checks import check
from app.documents import apply_edits, cost_usd, extract_all, header_row, line_dicts, load_samples
from app.export import to_csv, to_excel
from app.extractor import Extractor, Result
from tests.conftest import fake_client


class CountingExtractor:
    def __init__(self, invoice):
        self.invoice, self.calls = invoice, []

    def extract(self, name, data):
        self.calls.append(name)
        if name.endswith(".txt"):
            return Result(name, error="Only PDF, PNG, JPG, WEBP and GIF files can be read")
        return Result(name, invoice=self.invoice, input_tokens=1000, output_tokens=200)


def test_extract_all_reads_each_file_once_per_session(invoice):
    extractor, cache, progress = CountingExtractor(invoice), {}, []
    files = [("a.pdf", b"one"), ("b.pdf", b"two"), ("notes.txt", b"x")]
    docs = extract_all(files, extractor, cache, on_progress=lambda share, name: progress.append(share))
    assert [d.invoice is not None for d in docs] == [True, True, False]
    assert "Only PDF" in docs[2].error and progress[-1] == 1
    again = extract_all([("a-copy.pdf", b"one")], extractor, cache)  # same bytes, new name
    assert extractor.calls == ["a.pdf", "b.pdf", "notes.txt"] and again[0].invoice == invoice
    assert again[0].input_tokens == 0  # nothing new was paid for


def test_cost(invoice):
    docs = extract_all([("a.pdf", b"1"), ("b.pdf", b"2")], CountingExtractor(invoice), {})
    assert math.isclose(cost_usd(docs, "claude-opus-5-5"), (2000 * 4 + 400 * 20) / 1_000_000)
    assert cost_usd(docs, "some-other-model") is None


def test_samples_match_their_checks():
    docs = {d.filename: d for d in load_samples()}
    assert set(docs) == {"office-supplies-invoice.pdf", "print-house-invoice.pdf", "cafe-receipt.png"}
    assert all(d.from_sample for d in docs.values())
    assert check(docs["office-supplies-invoice.pdf"].invoice) == []
    assert check(docs["cafe-receipt.png"].invoice) == []
    assert check(docs["print-house-invoice.pdf"].invoice) == [
        "Subtotal plus tax is 21,500.00, but the total is 22,500.00."]


def test_edits_from_the_tables(invoice):
    header = header_row(invoice) | {"total": "37,791", "due_date": float("nan"), "vendor_name": "  "}
    lines = line_dicts(invoice) + [{"description": "", "quantity": None, "unit_price": None, "amount": None}]
    lines[0]["amount"] = "14500"
    edited = apply_edits(invoice, header, lines)
    assert edited.total == 37791 and edited.due_date is None and edited.vendor_name is None
    assert len(edited.line_items) == 2 and edited.line_items[0].amount == 14500  # blank row dropped


def test_excel_and_csv(invoice):
    docs = [("a.pdf", invoice, []), ("b.pdf", invoice, ["Check the total."])]
    book = load_workbook(io.BytesIO(to_excel(docs)))
    summary, lines = book["Invoices"], book["Line items"]
    assert summary["C2"].value == "Karachi Office Supplies" and summary["L2"].value == 37791
    assert summary["N3"].value == "Check the total." and summary["L2"].number_format == "#,##0.00"
    assert lines.max_row == 5 and lines["D2"].value == "Paper"
    text = to_csv(docs).decode("utf-8-sig")
    assert text.splitlines()[0].startswith("File,Type,Vendor") and len(text.splitlines()) == 3


def test_real_extractor_with_fake_client_end_to_end(invoice):
    docs = extract_all([("bill.pdf", b"%PDF")], Extractor(fake_client(invoice)), {})
    assert docs[0].invoice == invoice and docs[0].input_tokens == 1500
