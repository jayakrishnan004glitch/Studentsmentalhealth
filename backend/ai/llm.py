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


class ClaudeProvider:
    name = "claude"

    def __init__(self, api_key: str, model: str) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=2, timeout=60)
        self._model = model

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
        try:
            async with self._client.beta.messages.stream(
                model=self._model,
                max_tokens=8000,
                # Fixed system prompt, cached; documents ride on the user turn.
                system=[
                    {"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}
                ],
                messages=messages,
                # Chat needs no deep reasoning: keep latency and cost down.
                output_config={"effort": "low"},
                # On a safety-classifier decline, retry on a fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
            if final.stop_reason == "refusal":
                yield ("\n\n" if final.content else "") + DECLINED
        except anthropic.RateLimitError:
            log.warning("Claude API rate limited")
            yield UNAVAILABLE
        except anthropic.APIStatusError as exc:
            log.error("Claude API error %s: %s", exc.status_code, exc.message)
            yield UNAVAILABLE
        except anthropic.APIConnectionError:
            log.error("Claude API unreachable")
            yield UNAVAILABLE


def build_provider(
    kind: str, api_key: str, model: str, min_similarity: float = RELEVANT_SIMILARITY
) -> LLMProvider:
    if kind == "claude" and api_key:
        return ClaudeProvider(api_key, model)
    if kind == "claude":
        log.warning("LLM_PROVIDER=claude but ANTHROPIC_API_KEY is empty; using extractive replies")
    return ExtractiveProvider(min_similarity)
