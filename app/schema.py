"""What Claude extracts from each document. Claude's answer must match this shape exactly
(structured outputs), so there is no free text to parse."""

from typing import Literal

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str
    quantity: float | None = Field(description="Number of units; null if not printed")
    unit_price: float | None = Field(description="Price of one unit; null if not printed")
    amount: float | None = Field(description="Line total as printed; null if not printed")


class Invoice(BaseModel):
    document_type: Literal["invoice", "receipt", "other"]
    vendor_name: str | None = Field(description="The business that issued the document")
    vendor_tax_id: str | None = Field(description="NTN, GST, VAT or tax number of the vendor, as printed")
    customer_name: str | None
    invoice_number: str | None = Field(description="Invoice, bill or receipt number, as printed")
    invoice_date: str | None = Field(description="Issue date as YYYY-MM-DD")
    due_date: str | None = Field(description="Payment due date as YYYY-MM-DD")
    currency: str | None = Field(description="ISO 4217 code, e.g. PKR for Rs or Rupees, USD for $")
    line_items: list[LineItem]
    subtotal: float | None = Field(description="Total before tax, as printed")
    tax: float | None = Field(description="Total tax (GST/VAT/sales tax), as printed")
    total: float | None = Field(description="Amount payable, as printed")
