"""Sends one PDF or photo to Claude and gets back an Invoice (see schema.py)."""

import base64
import os
from dataclasses import dataclass, field
from pathlib import Path

import anthropic

from app.schema import Invoice

MAX_FILE_MB = 20  # the API takes requests up to 32 MB, and base64 makes files a third larger
MEDIA_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg",
               ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}

SYSTEM = """You extract data from invoices, bills and receipts for bookkeeping.
- Copy values as printed. Never calculate a value that isn't printed: leave it null.
- Amounts are plain numbers: no currency symbols or thousands separators (Rs. 1,250.00 -> 1250).
- Dates as YYYY-MM-DD. If the day/month order is ambiguous, use the document's country.
- One line item per printed line; skip lines that are only headings or subtotals.
- If the document is not an invoice or receipt, set document_type to "other" and leave the rest
  empty or null."""


class ExtractionError(Exception):
    pass


@dataclass
class Result:
    filename: str
    invoice: Invoice | None = None
    error: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    warnings: list[str] = field(default_factory=list)


def content_block(filename: str, data: bytes) -> dict:
    media_type = MEDIA_TYPES.get(Path(filename).suffix.lower())
    if media_type is None:
        raise ExtractionError("Only PDF, PNG, JPG, WEBP and GIF files can be read")
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise ExtractionError(f"The file is over {MAX_FILE_MB} MB")
    if not data:
        raise ExtractionError("The file is empty")
    source = {"type": "base64", "media_type": media_type,
              "data": base64.standard_b64encode(data).decode("ascii")}
    return {"type": "document" if media_type == "application/pdf" else "image", "source": source}


class Extractor:
    def __init__(self, client=None, model: str | None = None, effort: str | None = None):
        self._client = client
        self.model = model or os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
        self.effort = effort or os.environ.get("CLAUDE_EFFORT", "low")

    @property
    def client(self):
        if self._client is None:
            # Finds ANTHROPIC_API_KEY, or the login saved by `ant auth login`.
            self._client = anthropic.Anthropic(max_retries=3, timeout=300)
        return self._client

    def extract(self, filename: str, data: bytes) -> Result:
        result = Result(filename)
        try:
            block = content_block(filename, data)
            response = self.client.beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=SYSTEM,
                messages=[{"role": "user", "content": [
                    block, {"type": "text", "text": "Extract the data from this document."}]}],
                output_format=Invoice,
                output_config={"effort": self.effort},
                # If the model declines, the API retries on a fallback model in the same call.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except ExtractionError as exc:
            result.error = str(exc)
            return result
        except Exception as exc:  # the SDK's errors, and missing credentials
            result.error = describe_error(exc)
            return result

        usage = getattr(response, "usage", None)
        result.input_tokens = getattr(usage, "input_tokens", 0) or 0
        result.output_tokens = getattr(usage, "output_tokens", 0) or 0
        if response.stop_reason == "refusal":
            result.error = "Claude declined to read this document."
        elif response.stop_reason == "max_tokens":
            result.error = "The document is too long to read in one go. Split it into smaller files."
        elif response.parsed_output is None:
            result.error = "Claude's answer could not be read. Try again."
        else:
            result.invoice = response.parsed_output
        return result


def describe_error(exc: Exception) -> str:
    # CredentialsError: a sign-in profile is missing or broken. TypeError: no key and no profile
    # at all (the SDK raises it before sending anything).
    no_credentials = isinstance(exc, TypeError) and "authentication method" in str(exc)
    if no_credentials or isinstance(exc, (anthropic.AuthenticationError, anthropic.CredentialsError)):
        return ("No working Claude credentials. Run `ant auth login`, or set ANTHROPIC_API_KEY "
                "(see the README).")
    if isinstance(exc, anthropic.RateLimitError):
        return "Too many requests to Claude right now. Wait a minute and try again."
    if isinstance(exc, anthropic.BadRequestError):
        return f"Claude couldn't read this file: {exc.message}"
    if isinstance(exc, anthropic.APIStatusError):
        if "credit balance" in str(exc).lower():
            return "The Claude account has no credits left. Add some under Billing in the Console."
        return f"Claude API error {exc.status_code}. Try again later."
    if isinstance(exc, anthropic.APIConnectionError):
        return "Could not reach the Claude API. Check the internet connection."
    return f"Unexpected error: {type(exc).__name__}"
