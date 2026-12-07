"""LLM providers for the chat companion.

- ClaudeProvider: streams replies from the Claude API (official async SDK).
- ExtractiveProvider: no LLM at all. Quotes the best matching college
  document, or gives a fixed supportive reply. Used when no API key is set,
  and as the reply when the Claude API is unreachable.

The LLM never decides risk: crisis messages are caught by ai.safety before a
provider is ever called.
"""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol

import anthropic

from ai.prompts import SYSTEM_PROMPT, ContextDoc, user_turn_with_documents

log = logging.getLogger(__name__)

# Below this cosine similarity a document is treated as not relevant.
# Calibrated on bge-small-en-v1.5: on-topic questions scored 0.62-0.78,
# off-topic ones (no matching document) 0.41-0.54.
RELEVANT_SIMILARITY = 0.6


@dataclass(frozen=True)
class Turn:
    role: str  # "user" | "assistant"
    content: str


@dataclass(frozen=True)
class RetrievedDoc:
    doc: ContextDoc
    similarity: float


class LLMProvider(Protocol):
    name: str

    def stream_reply(
        self, history: list[Turn], question: str, docs: list[RetrievedDoc]
    ) -> AsyncIterator[str]:
        """Yields reply text fragments. history excludes the current question."""
        ...


# ------------------------------------------------------------------ extractive

NO_LLM_SUPPORT = (
    "Thanks for telling me. I'm here to listen. When things feel heavy, it can "
    "help to slow your breathing (in for 4, hold for 4, out for 6) and talk to "
    "someone you trust. If you'd like to speak to a counsellor, press "
    '"Get help now" at any time.'
)

NO_MATCH = (
    "I couldn't find this in the college documents I have. Please check with "
    "your class tutor or the department office. They will know the current rule."
)


def extractive_reply(docs: list[RetrievedDoc], min_similarity: float = RELEVANT_SIMILARITY) -> str:
    relevant = [d for d in docs if d.similarity >= min_similarity]
    if not relevant:
        return NO_MATCH if docs else NO_LLM_SUPPORT
    best = relevant[0].doc
    excerpt = best.content.strip()
    if len(excerpt) > 700:
        excerpt = excerpt[:700].rsplit(" ", 1)[0] + " …"
    quoted = "\n".join(f"> {line}" if line else ">" for line in excerpt.splitlines())
    return f"Here is what the college document says [{best.number}]:\n\n{quoted}"


class ExtractiveProvider:
    name = "extractive"

    def __init__(self, min_similarity: float = RELEVANT_SIMILARITY) -> None:
        self._min_similarity = min_similarity

    async def stream_reply(
        self, history: list[Turn], question: str, docs: list[RetrievedDoc]
    ) -> AsyncIterator[str]:
        yield extractive_reply(docs, self._min_similarity)


# ------------------------------------------------------------------ Claude

UNAVAILABLE = (
    "Sorry, I can't reply right now. Please try again in a minute. "
    'If you need someone now, press "Get help now".'
)
DECLINED = (
    "I'm not able to help with that one. If something is worrying you, the "
    'college counsellor can help. Press "Get help now" at any time.'
)

MAX_HISTORY_TURNS = 12  # last 6 exchanges; older turns are dropped


OPENROUTER_BASE_URL = "https://openrouter.ai/api"


class ClaudeProvider:
    """Claude through the Anthropic API directly, or through OpenRouter's
    Anthropic-compatible endpoint (same SDK, different base URL and auth)."""

    name = "claude"

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        auth_token: str | None = None,
        base_url: str | None = None,
        server_fallbacks: bool = True,
        min_similarity: float = RELEVANT_SIMILARITY,
        http_client=None,
    ) -> None:
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key,
            auth_token=auth_token,
            base_url=base_url,
            max_retries=2,
            timeout=60,
            http_client=http_client,
        )
        self._model = model
        # Server-side refusal fallback is an Anthropic API beta; OpenRouter
        # does its own routing, so it is only sent to Anthropic directly.
        self._server_fallbacks = server_fallbacks
        self._min_similarity = min_similarity

    def _stream(self, **params):
        if self._server_fallbacks:
            return self._client.beta.messages.stream(
                **params, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
            )
        return self._client.messages.stream(**params)

    async def stream_reply(
        self, history: list[Turn], question: str, docs: list[RetrievedDoc]
    ) -> AsyncIterator[str]:
        messages: list[dict] = [
            {"role": t.role, "content": t.content} for t in history[-MAX_HISTORY_TURNS:]
        ]
        # The API requires the first message to be from the user.
        while messages and messages[0]["role"] != "user":
            messages.pop(0)
        messages.append(
            {"role": "user", "content": user_turn_with_documents(question, [d.doc for d in docs])}
        )
        started = False
        try:
            async with self._stream(
                model=self._model,
                max_tokens=8000,
                # Fixed system prompt, cached; documents ride on the user turn.
                system=[
                    {"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}
                ],
                messages=messages,
                # Chat needs no deep reasoning: keep latency and cost down.
                output_config={"effort": "low"},
            ) as stream:
                async for text in stream.text_stream:
                    started = True
                    yield text
                final = await stream.get_final_message()
            if final.stop_reason == "refusal":
                yield ("\n\n" if started else "") + DECLINED
        except anthropic.APIStatusError as exc:
            # e.g. 402 no credits, 401 bad key, 429 rate limit, 5xx outage
            log.error("LLM API error %s: %s", exc.status_code, exc.message)
            yield self._fallback(started, docs)
        except anthropic.APIConnectionError:
            log.error("LLM API unreachable")
            yield self._fallback(started, docs)

    def _fallback(self, started: bool, docs: list[RetrievedDoc]) -> str:
        if started:  # reply cut off midway
            return "\n\n" + UNAVAILABLE
        # Nothing sent yet: still answer from the college documents if we can.
        return extractive_reply(docs, self._min_similarity)


def build_provider(
    kind: str,
    model: str,
    *,
    anthropic_api_key: str = "",
    openrouter_api_key: str = "",
    openrouter_model: str = "anthropic/claude-opus-5.5",
    min_similarity: float = RELEVANT_SIMILARITY,
) -> LLMProvider:
    if kind == "claude" and anthropic_api_key:
        return ClaudeProvider(model, api_key=anthropic_api_key, min_similarity=min_similarity)
    if kind == "claude" and openrouter_api_key:
        return ClaudeProvider(
            openrouter_model,
            auth_token=openrouter_api_key,
            base_url=OPENROUTER_BASE_URL,
            server_fallbacks=False,
            min_similarity=min_similarity,
        )
    if kind == "claude":
        log.warning("No ANTHROPIC_API_KEY or OPENROUTER_API_KEY set; using extractive replies")
    return ExtractiveProvider(min_similarity)
