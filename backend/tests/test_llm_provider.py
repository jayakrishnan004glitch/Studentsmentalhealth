"""Provider selection (Anthropic / OpenRouter / none) and API-error fallback.
Uses a fake HTTP transport: no network, no cost."""

import json

import httpx2 as httpx

from ai.llm import (
    OPENROUTER_BASE_URL,
    ClaudeProvider,
    ExtractiveProvider,
    RetrievedDoc,
    build_provider,
)
from ai.prompts import ContextDoc

DOCS = [RetrievedDoc(ContextDoc(1, "Library rules", "library", "Fine is Rs 2 per day."), 0.8)]


def test_build_provider_prefers_anthropic_then_openrouter() -> None:
    direct = build_provider("claude", "claude-opus-5-5", anthropic_api_key="sk-ant-x")
    assert isinstance(direct, ClaudeProvider) and direct._model == "claude-opus-5-5"

    via_or = build_provider("claude", "claude-opus-5-5", openrouter_api_key="sk-or-v1-x")
    assert isinstance(via_or, ClaudeProvider)
    assert via_or._model == "anthropic/claude-opus-5.5"
    assert str(via_or._client.base_url).rstrip("/") == OPENROUTER_BASE_URL
    assert via_or._server_fallbacks is False

    assert isinstance(build_provider("claude", "m"), ExtractiveProvider)
    assert isinstance(
        build_provider("extractive", "m", anthropic_api_key="sk-ant-x"), ExtractiveProvider
    )


def _provider(handler) -> tuple[ClaudeProvider, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(record))
    p = ClaudeProvider(
        "anthropic/claude-opus-5.5",
        auth_token="sk-or-v1-test",
        base_url=OPENROUTER_BASE_URL,
        server_fallbacks=False,
        min_similarity=0.6,
        http_client=client,
    )
    p._client = p._client.with_options(max_retries=0)
    return p, seen


async def test_no_credits_falls_back_to_quoting_documents() -> None:
    body = {"type": "error", "error": {"type": "billing_error", "message": "Insufficient credits"}}
    p, seen = _provider(lambda r: httpx.Response(402, json=body))
    reply = "".join([t async for t in p.stream_reply([], "library fine?", DOCS)])
    assert reply.startswith("Here is what the college document says [1]")

    request = seen[0]
    assert request.url == httpx.URL("https://openrouter.ai/api/v1/messages")
    assert request.headers["authorization"] == "Bearer sk-or-v1-test"
    sent = json.loads(request.content)
    assert sent["model"] == "anthropic/claude-opus-5.5"
    assert sent["output_config"] == {"effort": "low"}
    assert "fallbacks" not in sent  # Anthropic-only beta is not sent to OpenRouter
    assert "<documents>" in sent["messages"][-1]["content"]
