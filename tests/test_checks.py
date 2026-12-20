from app.checks import check
from app.schema import LineItem
from tests.conftest import make_invoice


def test_a_correct_invoice_has_no_warnings(invoice):
    assert check(invoice) == []


def test_wrong_line_maths():
    inv = make_invoice(line_items=[LineItem(description="Paper", quantity=10, unit_price=1450, amount=15400),
                                   LineItem(description="Toner", quantity=2, unit_price=8900, amount=17800)],
                       subtotal=33200, total=38691)
    assert check(inv) == ["Line 1 (Paper): 10 × 1,450.00 is not 15,400.00."]


def test_lines_must_add_up_to_the_subtotal():
    assert "The lines add up to 32,300.00, but the subtotal is 33,300.00." in check(
        make_invoice(subtotal=33300, total=38791))


def test_total_must_be_subtotal_plus_tax():
    assert check(make_invoice(total=38791)) == ["Subtotal plus tax is 37,791.00, but the total is 38,791.00."]


def test_without_subtotal_the_lines_are_compared_to_the_total():
    inv = make_invoice(subtotal=None, tax=None, total=30000)
    assert check(inv) == ["The lines add up to 32,300.00, but the total is 30,000.00."]


def test_rounding_is_allowed():
    assert check(make_invoice(tax=5491.4, total=37791.4)) == []


def test_missing_and_invalid_fields():
    inv = make_invoice(vendor_name=None, invoice_date="28/11/2026", total=None, subtotal=None, tax=None)
    warnings = check(inv)
    assert "No vendor name found." in warnings and "No total found." in warnings
    assert "Invoice date '28/11/2026' is not a valid date." in warnings


def test_missing_unit_prices_are_not_an_error():
    inv = make_invoice(line_items=[LineItem(description="Tea", quantity=4, unit_price=None, amount=720)],
                       subtotal=720, tax=None, total=720)
    assert check(inv) == []


def test_not_an_invoice():
    assert check(make_invoice(document_type="other")) == ["This doesn't look like an invoice or receipt."]
