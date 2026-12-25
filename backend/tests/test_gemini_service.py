import pytest
from pydantic import BaseModel

from app.core.config import settings
from app.services import gemini


class StructuredReply(BaseModel):
    title: str
    item_count: int


class FakeModels:
    def __init__(self, text: str):
        self.text = text
        self.request = None

    def generate_content(self, **kwargs):
        self.request = kwargs
        return type("FakeResponse", (), {"text": self.text})()


class FakeClient:
    def __init__(self, text: str):
        self.models = FakeModels(text)
        self.api_key = None
        self.http_options = None
        self.closed = False

    def __call__(self, *, api_key, http_options):
        self.api_key = api_key
        self.http_options = http_options
        return self

    def close(self):
        self.closed = True


def test_missing_api_key_fails_before_client_creation(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(
        gemini.genai,
        "Client",
        lambda **kwargs: pytest.fail("Client must not be created without an API key"),
    )

    with pytest.raises(gemini.GeminiNotConfiguredError, match="GEMINI_API_KEY"):
        gemini.generate_structured("make a response", StructuredReply)


def test_valid_structured_output_is_returned_as_validated_model(monkeypatch):
    fake_client = FakeClient('{"title":"Revision plan","item_count":3}')
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(gemini.genai, "Client", fake_client)

    result = gemini.generate_structured("make a response", StructuredReply)

    assert result == StructuredReply(title="Revision plan", item_count=3)
    assert isinstance(result, StructuredReply)
    assert fake_client.api_key == "test-key"
    assert fake_client.http_options.timeout == settings.gemini_timeout_seconds * 1000
    assert fake_client.http_options.retry_options.attempts == settings.gemini_max_retries + 1
    assert fake_client.models.request["config"].response_mime_type == "application/json"
    assert fake_client.models.request["config"].response_schema is StructuredReply
    assert fake_client.closed


@pytest.mark.parametrize(
    "output",
    [
        "not JSON",
        '{"title":"Revision plan","item_count":"three"}',
        '{"title":"Revision plan","item_count":3,"extra":"untrusted"}',
        '{"title":"Revision plan","item_count":NaN}',
    ],
)
def test_malformed_or_invalid_structured_output_is_rejected(monkeypatch, output):
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(gemini.genai, "Client", FakeClient(output))

    with pytest.raises(gemini.GeminiResponseError):
        gemini.generate_structured("make a response", StructuredReply)
