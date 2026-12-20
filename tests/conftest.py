from types import SimpleNamespace

import pytest

from app.schema import Invoice, LineItem


def make_invoice(**overrides) -> Invoice:
    values = dict(document_type="invoice", vendor_name="Karachi Office Supplies", vendor_tax_id=None,
                  customer_name=None, invoice_number="KOS-1", invoice_date="2026-11-28", due_date=None,
                  currency="PKR",
                  line_items=[LineItem(description="Paper", quantity=10, unit_price=1450, amount=14500),
                              LineItem(description="Toner", quantity=2, unit_price=8900, amount=17800)],
                  subtotal=32300, tax=5491, total=37791)
    values.update(overrides)
    return Invoice(**values)


class FakeMessages:
    """Stands in for client.beta.messages: records each request and returns a set response."""

    def __init__(self, response=None, error=None):
        self.calls, self.response, self.error = [], response, error

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def fake_client(invoice=None, stop_reason="end_turn", error=None):
    response = SimpleNamespace(parsed_output=invoice, stop_reason=stop_reason,
                               usage=SimpleNamespace(input_tokens=1500, output_tokens=300))
    return SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages(response, error)))


@pytest.fixture
def invoice():
    return make_invoice()
