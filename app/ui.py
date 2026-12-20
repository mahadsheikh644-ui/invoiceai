"""InvoiceAI page. Run: streamlit run app/ui.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # `streamlit run` adds only app/

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app.checks import check  # noqa: E402
from app.documents import apply_edits, cost_usd, extract_all, header_row, line_dicts, load_samples  # noqa: E402
from app.export import INVOICE_COLUMNS, invoice_row, to_csv, to_excel  # noqa: E402
from app.extractor import MEDIA_TYPES, Extractor  # noqa: E402

st.set_page_config(page_title="InvoiceAI", page_icon="🧾", layout="wide")
state = st.session_state
state.setdefault("docs", [])
state.setdefault("cache", {})
if "extractor" not in state:
    state.extractor = Extractor()
extractor = state.extractor

st.title("InvoiceAI")
st.write("Turn invoices and receipts (PDFs or photos) into a spreadsheet. Claude reads each "
         "document, the numbers are checked, and you can correct anything before downloading.")

files = st.file_uploader("Invoices and receipts", type=[t.lstrip(".") for t in MEDIA_TYPES],
                         accept_multiple_files=True)
left, right, _ = st.columns([1, 2.2, 2.4])
if left.button("Extract data", type="primary", disabled=not files, key="extract"):
    bar = st.progress(0.0, text="Starting...")
    state.docs = extract_all([(f.name, f.getvalue()) for f in files], extractor, state.cache,
                             on_progress=lambda share, name: bar.progress(share, text=f"Read {name}"))
    bar.empty()
if right.button("Try the samples (no API key needed)", key="samples"):
    state.docs = load_samples()

docs = state.docs
if not docs:
    st.info("Upload some files, or try the three samples: two PDF invoices and a photo of a receipt.")
    st.stop()

if any(d.from_sample for d in docs):
    st.caption("Sample results: these are the correct values for the bundled samples, shown "
               "without calling Claude. Upload your own files to see real extraction.")
else:
    cost = cost_usd(docs, extractor.model)
    tokens = sum(d.input_tokens + d.output_tokens for d in docs)
    if tokens:
        st.caption(f"{extractor.model} · {tokens:,} tokens" + (f" · about ${cost:.3f}" if cost else ""))

HEADER_LABELS = {
    "vendor_name": "Vendor", "vendor_tax_id": "Vendor tax ID", "customer_name": "Customer",
    "invoice_number": "Invoice no.", "invoice_date": "Date", "due_date": "Due date",
    "currency": "Currency", "subtotal": st.column_config.NumberColumn("Subtotal", format="%.2f"),
    "tax": st.column_config.NumberColumn("Tax", format="%.2f"),
    "total": st.column_config.NumberColumn("Total", format="%.2f"),
}
finished = []  # (filename, corrected invoice, warnings) for the summary and downloads
for number, doc in enumerate(docs):
    with st.expander(f"**{doc.filename}**", expanded=True):
        if doc.invoice is None:
            st.error(doc.error)
            continue
        header = st.data_editor(pd.DataFrame([header_row(doc.invoice)]), hide_index=True,
                                key=f"header-{number}-{doc.filename}", width="stretch",
                                column_config=HEADER_LABELS)
        lines = st.data_editor(
            pd.DataFrame(line_dicts(doc.invoice), columns=["description", "quantity", "unit_price", "amount"]),
            num_rows="dynamic", hide_index=True, key=f"lines-{number}-{doc.filename}",
            width="stretch",
            column_config={"description": st.column_config.TextColumn("Description"),
                           "quantity": st.column_config.NumberColumn("Qty", format="%g"),
                           "unit_price": st.column_config.NumberColumn("Unit price", format="%.2f"),
                           "amount": st.column_config.NumberColumn("Amount", format="%.2f")})
        invoice = apply_edits(doc.invoice, header.to_dict("records")[0], lines.to_dict("records"))
        warnings = check(invoice)
        for warning in warnings:
            st.warning(warning)
        if not warnings:
            st.success("Totals add up.")
        finished.append((doc.filename, invoice, warnings))

if finished:
    st.subheader("All documents")
    st.dataframe(pd.DataFrame([invoice_row(*doc) for doc in finished], columns=INVOICE_COLUMNS),
                 hide_index=True, width="stretch")
    one, two, _ = st.columns([1, 1, 4])
    one.download_button("Download Excel", to_excel(finished), "invoices.xlsx", key="xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    two.download_button("Download CSV", to_csv(finished), "invoices.csv", mime="text/csv", key="csv")
