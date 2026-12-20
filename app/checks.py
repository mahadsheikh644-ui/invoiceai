"""Checks the numbers add up. Reading a scan can go wrong (a 1 read as a 7), and these checks
catch most of those mistakes before they reach the books."""

from datetime import date

from app.schema import Invoice


def _close(a: float, b: float) -> bool:
    """Equal within rounding: one unit of currency, or 0.5% on large amounts."""
    return abs(a - b) <= max(1.0, abs(b) * 0.005)


def check(invoice: Invoice) -> list[str]:
    if invoice.document_type == "other":
        return ["This doesn't look like an invoice or receipt."]
    warnings = []
    if not invoice.vendor_name:
        warnings.append("No vendor name found.")
    if invoice.total is None:
        warnings.append("No total found.")
    for label, value in (("Invoice date", invoice.invoice_date), ("Due date", invoice.due_date)):
        if value:
            try:
                date.fromisoformat(value)
            except ValueError:
                warnings.append(f"{label} {value!r} is not a valid date.")
    if not invoice.invoice_date:
        warnings.append("No invoice date found.")

    for number, item in enumerate(invoice.line_items, 1):
        if None not in (item.quantity, item.unit_price, item.amount) and not _close(
                item.quantity * item.unit_price, item.amount):
            warnings.append(f"Line {number} ({item.description}): {item.quantity:g} × "
                            f"{item.unit_price:,.2f} is not {item.amount:,.2f}.")

    amounts = [item.amount for item in invoice.line_items]
    if amounts and None not in amounts:
        lines_total = sum(amounts)
        expected = invoice.subtotal if invoice.subtotal is not None else (
            invoice.total if not invoice.tax else None)
        if expected is not None and not _close(lines_total, expected):
            name = "subtotal" if invoice.subtotal is not None else "total"
            warnings.append(f"The lines add up to {lines_total:,.2f}, but the {name} is {expected:,.2f}.")

    if None not in (invoice.subtotal, invoice.total):
        expected_total = invoice.subtotal + (invoice.tax or 0)
        if not _close(expected_total, invoice.total):
            warnings.append(f"Subtotal plus tax is {expected_total:,.2f}, but the total is "
                            f"{invoice.total:,.2f}.")
    return warnings
