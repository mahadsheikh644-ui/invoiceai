"""Builds the sample documents in samples/ and their correct data (samples/answers.json).

The businesses are made up. The print-house invoice has a deliberate mistake (its total is
1,000 too high), to show the checks catching it.
Run: python scripts/make_samples.py   (needs reportlab and pillow: pip install -r requirements-dev.txt)
"""

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent.parent / "samples"

SUPPLIES = {
    "document_type": "invoice", "vendor_name": "Karachi Office Supplies (Pvt) Ltd",
    "vendor_tax_id": "NTN 4410982-7", "customer_name": "Glow Hair & Beauty",
    "invoice_number": "KOS-2026-0412", "invoice_date": "2026-11-28", "due_date": "2026-12-12",
    "currency": "PKR",
    "line_items": [
        {"description": "A4 copy paper, 80 gsm (ream)", "quantity": 10, "unit_price": 1450, "amount": 14500},
        {"description": "Printer toner, black", "quantity": 2, "unit_price": 8900, "amount": 17800},
        {"description": "Appointment cards (box of 500)", "quantity": 3, "unit_price": 2200, "amount": 6600},
    ],
    "subtotal": 38900, "tax": 6613, "total": 45513,
}
PRINT_HOUSE = {
    "document_type": "invoice", "vendor_name": "Lahore Print House",
    "vendor_tax_id": None, "customer_name": "Smile Dental Clinic",
    "invoice_number": "LPH/1187", "invoice_date": "2026-12-03", "due_date": None, "currency": "PKR",
    "line_items": [
        {"description": "Flyers, A5 full colour", "quantity": 1000, "unit_price": 12, "amount": 12000},
        {"description": "Roll-up banner with stand", "quantity": 1, "unit_price": 9500, "amount": 9500},
    ],
    "subtotal": 21500, "tax": None, "total": 22500,
}
# The receipt prints no unit prices, so the right answer leaves them empty.
RECEIPT = {
    "document_type": "receipt", "vendor_name": "Chai Corner Cafe", "vendor_tax_id": None,
    "customer_name": None, "invoice_number": "R-30519", "invoice_date": "2026-12-15",
    "due_date": None, "currency": "PKR",
    "line_items": [
        {"description": "Doodh patti", "quantity": 4, "unit_price": None, "amount": 720},
        {"description": "Chicken sandwich", "quantity": 2, "unit_price": None, "amount": 1300},
        {"description": "Samosa", "quantity": 6, "unit_price": None, "amount": 540},
    ],
    "subtotal": 2560, "tax": 410, "total": 2970,
}


def rs(value) -> str:
    return f"Rs. {value:,.0f}"


def invoice_pdf(path: Path, data: dict, address: str, tax_label: str):
    pdf = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 60
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, y, data["vendor_name"])
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, y - 16, address)
    if data["vendor_tax_id"]:
        pdf.drawString(50, y - 30, data["vendor_tax_id"])
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawRightString(width - 50, y, "INVOICE")
    pdf.setFont("Helvetica", 10)
    pdf.drawRightString(width - 50, y - 18, f"Invoice # {data['invoice_number']}")
    day = data["invoice_date"].split("-")
    pdf.drawRightString(width - 50, y - 32, f"Date: {day[2]}/{day[1]}/{day[0]}")
    if data["due_date"]:
        due = data["due_date"].split("-")
        pdf.drawRightString(width - 50, y - 46, f"Due: {due[2]}/{due[1]}/{due[0]}")
    y -= 90
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(50, y, "Bill to:")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(95, y, data["customer_name"])
    y -= 34
    pdf.setFont("Helvetica-Bold", 10)
    for x, label, right in ((50, "Description", False), (360, "Qty", True), (450, "Rate", True), (545, "Amount", True)):
        (pdf.drawRightString if right else pdf.drawString)(x, y, label)
    pdf.line(50, y - 6, 545, y - 6)
    pdf.setFont("Helvetica", 10)
    for item in data["line_items"]:
        y -= 22
        pdf.drawString(50, y, item["description"])
        pdf.drawRightString(360, y, f"{item['quantity']:,}")
        pdf.drawRightString(450, y, f"{item['unit_price']:,}")
        pdf.drawRightString(545, y, f"{item['amount']:,}")
    pdf.line(50, y - 10, 545, y - 10)
    y -= 30
    rows = [("Subtotal", data["subtotal"])]
    if data["tax"]:
        rows.append((tax_label, data["tax"]))
    rows.append(("Total payable", data["total"]))
    for label, value in rows:
        pdf.setFont("Helvetica-Bold" if label.startswith("Total") else "Helvetica", 11)
        pdf.drawRightString(450, y, label)
        pdf.drawRightString(545, y, rs(value))
        y -= 18
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(50, 60, "Thank you for your business. Payment by bank transfer to Meezan Bank.")
    pdf.save()


def receipt_png(path: Path, data: dict):
    width, height = 520, 560
    image = Image.new("RGB", (width, height), "#fbf8f1")
    draw = ImageDraw.Draw(image)
    big, font = ImageFont.load_default(28), ImageFont.load_default(20)
    y = 30

    def center(text, f=font):
        nonlocal y
        draw.text((width / 2, y), text, font=f, fill="#222", anchor="ma")
        y += 34

    def row(left, right):
        nonlocal y
        draw.text((40, y), left, font=font, fill="#222")
        draw.text((width - 40, y), right, font=font, fill="#222", anchor="ra")
        y += 32

    center(data["vendor_name"].upper(), big)
    center("Main Boulevard, Gulberg, Lahore")
    center("Tel 042-3575 1122")
    y += 10
    row(f"Receipt {data['invoice_number']}", "15-12-2026 16:42")
    draw.line((40, y, width - 40, y), fill="#999")
    y += 14
    for item in data["line_items"]:
        row(f"{item['quantity']} x {item['description']}", f"{item['amount']:,}")
    draw.line((40, y, width - 40, y), fill="#999")
    y += 14
    row("Subtotal", f"{data['subtotal']:,}")
    row("GST 16%", f"{data['tax']:,}")
    row("TOTAL Rs.", f"{data['total']:,}")
    y += 20
    center("Paid by card. Shukriya!")
    # Make it look photographed: slightly tilted and soft.
    photo = image.rotate(-2.5, expand=True, fillcolor="#d9d4c7").filter(ImageFilter.GaussianBlur(0.6))
    photo.save(path)


def main():
    OUT.mkdir(exist_ok=True)
    invoice_pdf(OUT / "office-supplies-invoice.pdf", SUPPLIES,
                "Plot 14, Sector 7, Korangi Industrial Area, Karachi", "GST 17%")
    invoice_pdf(OUT / "print-house-invoice.pdf", PRINT_HOUSE, "22 Hall Road, Lahore", "")
    receipt_png(OUT / "cafe-receipt.png", RECEIPT)
    answers = {"office-supplies-invoice.pdf": SUPPLIES, "print-house-invoice.pdf": PRINT_HOUSE,
               "cafe-receipt.png": RECEIPT}
    (OUT / "answers.json").write_text(json.dumps(answers, indent=2), encoding="utf-8")
    print("Wrote", ", ".join(sorted(answers)), "and answers.json to", OUT)


if __name__ == "__main__":
    main()
