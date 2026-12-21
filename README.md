# InvoiceAI

[![Tests](https://github.com/mahadsheikh644-ui/invoiceai/actions/workflows/ci.yml/badge.svg)](https://github.com/mahadsheikh644-ui/invoiceai/actions/workflows/ci.yml)

**Turn invoices and receipts into a spreadsheet.** Upload PDFs or phone photos of bills, and
Claude reads the vendor, invoice number, dates, line items, tax and totals. The numbers are checked,
you can correct anything in the table, and you download Excel or CSV for your accountant or your
bookkeeping software.

![Extracted invoices](docs/invoices.jpg)

## What it does

- **PDFs and photos** (PDF, PNG, JPG, WEBP, GIF, up to 20 MB each), several at once.
- **A fixed set of fields**: document type, vendor and tax number (NTN/GST/VAT), customer,
  invoice number, issue and due dates, currency, line items (description, quantity, unit price,
  amount), subtotal, tax and total.
- **Checks the maths**: each line's quantity × price, the lines against the subtotal, and
  subtotal + tax against the total. A misread digit or a wrong bill gets a warning instead of
  slipping into the books.
- **Correct before you export**: every value is editable, and the checks rerun as you type.
- **Excel with two sheets** (one row per invoice, and every line item) or CSV.
- **Cost shown** for each batch, and a file already read in the session is never paid for twice.

![The checks catching a wrong total](docs/checks.jpg)

## How it works

| Part | Where |
|---|---|
| The fields Claude fills in (Pydantic) | `app/schema.py` |
| Sending a file to Claude | `app/extractor.py` |
| Arithmetic checks | `app/checks.py` |
| Batches, samples, cost, corrections | `app/documents.py` |
| Excel and CSV | `app/export.py` |
| The page (Streamlit) | `app/ui.py` |

**Design choices**

- **Structured outputs.** The Pydantic model is sent to the Claude API as the required answer
  format, so the reply always parses into an `Invoice`: no fragile text parsing.
- **Copy, don't calculate.** Claude is told to leave unprinted values empty instead of working them
  out. Then the checks compare what was actually printed, which is what catches mistakes on the bill.
- **Claude Opus 5.5 at low effort.** Reading a document needs care, not long reasoning; low effort
  keeps it fast and cheap, and the page shows what each batch cost. Both are settings.
- **Refusal fallback on.** If the model declines a document, the API retries on a fallback model in
  the same call.
- **Plain error messages** for missing credentials, rate limits, no credits and network problems.

## Run it

You need access to the Claude API. On your own computer, the easiest way is to sign in once with
Anthropic's CLI (no key to copy): `ant auth login` (the CLI is at
https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart). Or create an API key in the
[Claude Console](https://platform.claude.com) and set `ANTHROPIC_API_KEY`.

```bash
pip install -r requirements.txt
streamlit run app/ui.py
```

**With Docker** (needs an API key):

```bash
cp .env.example .env               # then put your key in ANTHROPIC_API_KEY
docker compose up -d --build --wait
```

Open http://localhost:8503. **No key yet?** Click "Try the samples": it shows the three bundled
samples (two PDF invoices and a receipt photo, in `samples/`) with their correct data, without
calling Claude.

## Test it

```bash
pytest
```

35 tests cover what is sent to Claude (file types, size limits, model, effort, structured output,
fallback), refusals and cut-off answers, every API error, the arithmetic checks, batches and the
session cache, cost, corrections from the tables, the Excel and CSV files, and the page itself
(Streamlit's test runner). No test calls the real API.

The samples are made by `scripts/make_samples.py`; the businesses on them are made up.

## Limits and next steps

- Real extraction quality depends on the scan; blurry photos produce warnings rather than silent
  errors, but they still need a human look.
- Batches are read one after another. For hundreds of files, the Message Batches API would halve
  the cost, with results within hours.
- Possible additions: push straight into QuickBooks, Xero or Google Sheets; read invoices from an
  email inbox; group spending by vendor and month.

## Still typing invoices in by hand?

I can adapt this to the paperwork you deal with, such as purchase orders, bank statements or forms, and
send the results to a spreadsheet or database.
