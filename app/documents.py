"""The work behind the page, kept out of the Streamlit script so it can be tested:
extracting a batch of files, the samples, cost, and applying the user's corrections."""

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from app.schema import Invoice, LineItem

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
# US dollars per million input / output tokens
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}

HEADER_FIELDS = ["vendor_name", "vendor_tax_id", "customer_name", "invoice_number", "invoice_date",
                 "due_date", "currency", "subtotal", "tax", "total"]
NUMBER_FIELDS = {"subtotal", "tax", "total", "quantity", "unit_price", "amount"}


@dataclass
class Doc:
    filename: str
    invoice: Invoice | None
    error: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    from_sample: bool = False


def extract_all(files: list[tuple[str, bytes]], extractor, cache: dict, on_progress=None) -> list[Doc]:
    """Extract each file. Files already read in this session come from `cache` (no second charge)."""
    docs = []
    for number, (name, data) in enumerate(files, 1):
        key = hashlib.sha256(data).hexdigest()
        if key in cache:
            docs.append(Doc(name, cache[key]))
        else:
            result = extractor.extract(name, data)
            if result.invoice is not None:
                cache[key] = result.invoice
            docs.append(Doc(name, result.invoice, result.error, result.input_tokens, result.output_tokens))
        if on_progress:
            on_progress(number / len(files), name)
    return docs


def load_samples() -> list[Doc]:
    """The bundled sample documents with their correct data, so the page can be tried without
    a Claude API key."""
    answers = json.loads((SAMPLES / "answers.json").read_text(encoding="utf-8"))
    return [Doc(name, Invoice.model_validate(data), from_sample=True) for name, data in answers.items()]


def cost_usd(docs: list[Doc], model: str) -> float | None:
    if model not in PRICES:
        return None
    price_in, price_out = PRICES[model]
    tokens_in = sum(d.input_tokens for d in docs)
    tokens_out = sum(d.output_tokens for d in docs)
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


def header_row(invoice: Invoice) -> dict:
    return {name: getattr(invoice, name) for name in HEADER_FIELDS}


def line_dicts(invoice: Invoice) -> list[dict]:
    return [item.model_dump() for item in invoice.line_items]


def apply_edits(invoice: Invoice, header: dict, lines: list[dict]) -> Invoice:
    """The invoice with the user's corrections from the editable tables."""
    values = invoice.model_dump()
    values.update({name: _clean(name, header.get(name)) for name in HEADER_FIELDS})
    values["line_items"] = [
        LineItem(**{name: _clean(name, row.get(name)) for name in LineItem.model_fields})
        for row in lines if str(row.get("description") or "").strip()]
    return Invoice.model_validate(values)


def _clean(name: str, value):
    """Table cells arrive as NaN/None/'' when empty, and as text after typing."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if name == "description":
        return str(value).strip()
    if name in NUMBER_FIELDS:
        try:
            return float(str(value).replace(",", ""))
        except ValueError:
            return None
    text = str(value).strip()
    return text or None
