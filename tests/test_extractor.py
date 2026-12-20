import base64

import anthropic
import httpx2 as httpx  # the HTTP library the Anthropic SDK uses
import pytest

from app.extractor import Extractor, ExtractionError, content_block, describe_error
from tests.conftest import fake_client

PDF = b"%PDF-1.7 fake"


def test_pdfs_go_as_documents_and_photos_as_images():
    block = content_block("Bill.PDF", PDF)
    assert block["type"] == "document" and block["source"]["media_type"] == "application/pdf"
    assert base64.b64decode(block["source"]["data"]) == PDF
    assert content_block("receipt.jpg", b"jpeg")["type"] == "image"
    assert content_block("receipt.jpeg", b"jpeg")["source"]["media_type"] == "image/jpeg"


@pytest.mark.parametrize("name, data, message", [
    ("notes.docx", b"x", "Only PDF"), ("empty.pdf", b"", "empty"),
    ("huge.pdf", b"x" * (20 * 1024 * 1024 + 1), "over 20 MB"),
])
def test_bad_files_are_refused_before_calling_claude(name, data, message):
    with pytest.raises(ExtractionError, match=message):
        content_block(name, data)


def test_the_request_sent_to_claude(invoice):
    client = fake_client(invoice)
    result = Extractor(client, model="claude-opus-5-5", effort="low").extract("bill.pdf", PDF)
    assert result.invoice == invoice and result.error == ""
    assert (result.input_tokens, result.output_tokens) == (1500, 300)
    call = client.beta.messages.calls[0]
    assert call["model"] == "claude-opus-5-5" and call["output_config"] == {"effort": "low"}
    assert call["output_format"].__name__ == "Invoice"
    assert call["fallbacks"] == "default" and call["betas"] == ["server-side-fallback-2026-07-01"]
    assert "Never calculate" in call["system"]
    document, instruction = call["messages"][0]["content"]
    assert document["type"] == "document" and instruction["type"] == "text"


def test_an_unsupported_file_makes_no_api_call(invoice):
    client = fake_client(invoice)
    result = Extractor(client).extract("notes.txt", b"hello")
    assert "Only PDF" in result.error and client.beta.messages.calls == []


@pytest.mark.parametrize("stop_reason, message", [
    ("refusal", "declined"), ("max_tokens", "too long"), ("end_turn", "could not be read"),
])
def test_answers_without_a_result(stop_reason, message):
    result = Extractor(fake_client(None, stop_reason)).extract("bill.pdf", PDF)
    assert message in result.error and result.invoice is None


def _status_error(cls, status, text="error"):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls(text, response=httpx.Response(status, request=request), body=None)


@pytest.mark.parametrize("error, message", [
    (_status_error(anthropic.AuthenticationError, 401), "ant auth login"),
    (anthropic.CredentialsError("no profile"), "ant auth login"),
    (TypeError('"Could not resolve authentication method. Expected one of api_key..."'), "ant auth login"),
    (_status_error(anthropic.RateLimitError, 429), "Wait a minute"),
    (_status_error(anthropic.BadRequestError, 400, "Your credit balance is too low"), "couldn't read"),
    (_status_error(anthropic.InternalServerError, 500), "error 500"),
    (anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com")), "internet"),
])
def test_api_errors_become_plain_messages(error, message):
    result = Extractor(fake_client(error=error)).extract("bill.pdf", PDF)
    assert message in result.error and result.invoice is None


def test_credit_errors_are_explained():
    error = _status_error(anthropic.PermissionDeniedError, 403, "credit balance is too low")
    assert "no credits" in describe_error(error)


def test_model_and_effort_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("CLAUDE_MODEL", "claude-sonnet-5-5")
    monkeypatch.setenv("CLAUDE_EFFORT", "medium")
    extractor = Extractor(fake_client())
    assert (extractor.model, extractor.effort) == ("claude-sonnet-5-5", "medium")
