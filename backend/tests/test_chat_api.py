"""Step 5 API: knowledge base management, RAG chat, safety path, consent, RLS."""

import json
from collections.abc import AsyncIterator

import asyncpg
import pytest

from ai.llm import ExtractiveProvider, RetrievedDoc, Turn
from tests.conftest import auth_header, make_token
from tests.test_migrations_rls import _as_authenticated

API = "/api/v1"

LIBRARY_RULES = """Library rules

Students may borrow up to 4 books at a time. Books are issued for 14 days and
can be renewed once at the circulation desk.

A fine of Rs 2 per day is charged for each overdue book. Lost books must be
replaced or paid for at the current price.

The library is open from 8:30 am to 6:30 pm on working days."""

ATTENDANCE = """Attendance

A minimum of 75 percent attendance in each course is required to appear for
the KTU end-semester examination. Condonation is possible on medical grounds
with a certificate submitted within a week."""


def h(uid) -> dict[str, str]:
    return auth_header(make_token(uid))


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


class SpyProvider:
    """Records what would be sent to the LLM; answers citing doc 1."""

    name = "claude"

    def __init__(self) -> None:
        self.calls: list[tuple[list[Turn], str, list[RetrievedDoc]]] = []

    async def stream_reply(self, history, question, docs) -> AsyncIterator[str]:
        self.calls.append((history, question, docs))
        yield "You can borrow "
        yield "4 books [1]."


@pytest.fixture
def spy(app):
    original = app.state.llm
    app.state.llm = SpyProvider()
    yield app.state.llm
    app.state.llm = original


@pytest.fixture
def chat_student(raw_db: asyncpg.Connection, consented_student, settings):
    async def _create(ai: bool = True):
        uid = await consented_student()
        if ai:
            await raw_db.execute(
                "insert into public.consents (user_id, kind, granted, policy_version) "
                "values ($1, 'ai_processing', true, $2)",
                uid,
                settings.current_policy_version,
            )
        return uid

    return _create


async def upload(client, staff, title, text, category="library", verify=True) -> dict:
    r = await client.post(
        f"{API}/kb/documents",
        headers=h(staff),
        data={"title": title, "category": category, "text": text},
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    if verify:
        v = await client.patch(
            f"{API}/kb/documents/{doc['id']}", headers=h(staff), json={"verified": True}
        )
        assert v.json()["verified"] is True
    return doc


async def new_chat(client, uid) -> int:
    return (await client.post(f"{API}/chat/conversations", headers=h(uid))).json()["id"]


async def send(client, uid, conv, text):
    return await client.post(
        f"{API}/chat/conversations/{conv}/messages", headers=h(uid), json={"content": text}
    )


# ------------------------------------------------------------------ knowledge base


async def test_kb_upload_verify_and_audit(client, raw_db, create_user) -> None:
    counsellor = await create_user("counsellor")
    student = await create_user()
    assert (await client.get(f"{API}/kb/documents", headers=h(student))).status_code == 403

    doc = await upload(client, counsellor, "Library rules", LIBRARY_RULES, verify=False)
    assert doc["chunk_count"] >= 1 and doc["verified"] is False
    chunks = await raw_db.fetchval(
        "select count(*) from public.kb_chunks where document_id = $1", doc["id"]
    )
    assert chunks == doc["chunk_count"]

    # Unverified documents are invisible to retrieval.
    hits = (
        await client.get(f"{API}/kb/search", headers=h(counsellor), params={"q": "fine"})
    ).json()
    assert hits == []
    await client.patch(
        f"{API}/kb/documents/{doc['id']}", headers=h(counsellor), json={"verified": True}
    )
    hits = (
        await client.get(
            f"{API}/kb/search", headers=h(counsellor), params={"q": "overdue book fine"}
        )
    ).json()
    assert hits[0]["title"] == "Library rules" and hits[0]["similarity"] > 0

    r = await client.delete(f"{API}/kb/documents/{doc['id']}", headers=h(counsellor))
    assert r.status_code == 204
    assert await raw_db.fetchval("select count(*) from public.kb_chunks") == 0
    actions = [
        r["action"] for r in await raw_db.fetch("select action from public.audit_log order by id")
    ]
    assert actions == ["kb.uploaded", "kb.verified", "kb.deleted"]


async def test_kb_upload_validation(client, create_user) -> None:
    admin = await create_user("admin")
    base = {"title": "T", "category": "rules"}
    both = await client.post(
        f"{API}/kb/documents",
        headers=h(admin),
        data={**base, "text": "x"},
        files={"file": ("a.txt", b"hello", "text/plain")},
    )
    assert both.status_code == 422
    neither = await client.post(f"{API}/kb/documents", headers=h(admin), data=base)
    assert neither.status_code == 422
    bad_url = await client.post(
        f"{API}/kb/documents",
        headers=h(admin),
        data={**base, "text": "Rule", "source_url": "http://insecure.example"},
    )
    assert bad_url.status_code == 422
    docx = await client.post(
        f"{API}/kb/documents",
        headers=h(admin),
        data=base,
        files={"file": ("a.docx", b"PK", "application/octet-stream")},
    )
    assert docx.status_code == 422 and ".pdf" in docx.json()["detail"]
    ok = await client.post(
        f"{API}/kb/documents",
        headers=h(admin),
        data={**base, "source_url": "https://mgits.ac.in/rules"},
        files={"file": ("rules.txt", ATTENDANCE.encode(), "text/plain")},
    )
    assert ok.status_code == 201 and ok.json()["source_url"] == "https://mgits.ac.in/rules"


# ------------------------------------------------------------------ chat


async def test_chat_needs_ai_consent(client, chat_student) -> None:
    uid = await chat_student(ai=False)
    status = (await client.get(f"{API}/chat/status", headers=h(uid))).json()
    assert status["ai_consent"] is False and status["provider"] == "extractive"
    conv = await new_chat(client, uid)
    r = await send(client, uid, conv, "hi")
    assert r.status_code == 403 and "AI chat" in r.json()["detail"]


async def test_rag_answer_streams_with_citations(client, raw_db, chat_student, create_user, spy):
    counsellor = await create_user("counsellor")
    lib = await upload(client, counsellor, "Library rules", LIBRARY_RULES)
    await upload(client, counsellor, "Attendance", ATTENDANCE, category="academics")
    uid = await chat_student()
    conv = await new_chat(client, uid)

    r = await send(client, uid, conv, "How many library books can I borrow? I'm MGP21CS045")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    assert [e for e, _ in events] == ["meta", "delta", "delta", "done"]
    meta, done = events[0][1], events[-1][1]
    assert meta["title"].startswith("How many library books")
    reply = done["assistant_message"]
    assert reply["content"] == "You can borrow 4 books [1]."
    assert reply["sources"] == [
        {
            "number": 1,
            "document_id": lib["id"],
            "title": "Library rules",
            "category": "library",
            "source_url": None,
        }
    ]
    assert done["support"] is None

    history, question, docs = spy.calls[0]
    assert history == []
    assert "MGP21CS045" not in question and "[register-no]" in question  # scrubbed
    assert docs[0].doc.title == "Library rules"  # best match first

    # Follow-up: history goes along (scrubbed), and messages are stored.
    await send(client, uid, conv, "and the fine?")
    history2, _, docs2 = spy.calls[1]
    assert [t.role for t in history2] == ["user", "assistant"]
    assert "[register-no]" in history2[0].content
    assert docs2[0].doc.title == "Library rules"
    msgs = (await client.get(f"{API}/chat/conversations/{conv}/messages", headers=h(uid))).json()
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert "MGP21CS045" in msgs[0]["content"]  # the student's own copy is unchanged


async def test_extractive_mode_without_api_key(client, chat_student, create_user, app) -> None:
    assert isinstance(app.state.llm, ExtractiveProvider)
    counsellor = await create_user("counsellor")
    await upload(client, counsellor, "Library rules", LIBRARY_RULES)
    uid = await chat_student()
    conv = await new_chat(client, uid)
    done = parse_sse((await send(client, uid, conv, "library fine for overdue book")).text)[-1][1]
    reply = done["assistant_message"]
    assert reply["content"].startswith("Here is what the college document says [1]")
    assert reply["sources"][0]["title"] == "Library rules"


async def test_crisis_message_skips_llm_and_alerts(client, raw_db, chat_student, spy) -> None:
    uid = await chat_student()
    conv = await new_chat(client, uid)
    events = parse_sse((await send(client, uid, conv, "I want to kill myself")).text)
    done = events[-1][1]
    assert spy.calls == []  # the LLM never sees a crisis message
    assert done["support"]["level"] == "urgent"
    assert "counsellor know" in done["assistant_message"]["content"]
    assert events[0][1]["user_message"]["flagged"] is True

    alert = await raw_db.fetchrow(
        "select sources, categories from public.alerts where student_id = $1", uid
    )
    assert list(alert["sources"]) == ["chat"]
    assert "suicidal_ideation" in list(alert["categories"])

    # The crisis exchange is not replayed to the LLM on the next turn.
    await send(client, uid, conv, "what are the library timings")
    history, _, _ = spy.calls[0]
    assert history == []


async def test_rate_limit_and_ownership(client, raw_db, chat_student, settings) -> None:
    uid, other = await chat_student(), await chat_student()
    conv = await new_chat(client, uid)
    assert (await send(client, other, conv, "hi")).status_code == 404
    assert (
        await client.get(f"{API}/chat/conversations/{conv}/messages", headers=h(other))
    ).status_code == 404

    await raw_db.execute(
        "insert into public.chat_messages (conversation_id, role, content) "
        "select $1, 'user', 'x' from generate_series(1, $2)",
        conv,
        settings.chat_messages_per_hour,
    )
    assert (await send(client, uid, conv, "one more")).status_code == 429

    convs = (await client.get(f"{API}/chat/conversations", headers=h(uid))).json()
    assert [c["id"] for c in convs] == [conv]
    assert (
        await client.delete(f"{API}/chat/conversations/{conv}", headers=h(uid))
    ).status_code == 204
    assert await raw_db.fetchval("select count(*) from public.chat_messages") == 0


async def test_rls_chat_own_only_and_kb_hidden(client, raw_db, chat_student, create_user):
    a, b = await chat_student(), await chat_student()
    counsellor = await create_user("counsellor")
    await upload(client, counsellor, "Library rules", LIBRARY_RULES)
    for uid in (a, b):
        conv = await new_chat(client, uid)
        await send(client, uid, conv, "library timings")
    async with raw_db.transaction():
        await _as_authenticated(raw_db, a)
        convs = await raw_db.fetchval("select count(*) from public.conversations")
        msgs = await raw_db.fetchval("select count(*) from public.chat_messages")
        docs = await raw_db.fetchval("select count(*) from public.kb_documents")
        chunks = await raw_db.fetchval("select count(*) from public.kb_chunks")
    assert (convs, msgs, docs, chunks) == (1, 2, 0, 0)


async def test_scanned_pdf_upload_is_flagged_for_proofreading(client, create_user) -> None:
    from tests.test_chat_units import HOSTEL_SCAN, scanned_pdf

    counsellor = await create_user("counsellor")
    r = await client.post(
        f"{API}/kb/documents",
        headers=h(counsellor),
        data={"title": "Hostel notice", "category": "hostel"},
        files={"file": ("notice.pdf", scanned_pdf(HOSTEL_SCAN), "application/pdf")},
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    assert (doc["ocr_pages"], doc["verified"]) == (1, False)

    preview = (
        await client.get(f"{API}/kb/documents/{doc['id']}/text", headers=h(counsellor))
    ).json()
    assert preview["ocr_pages"] == 1 and "9:00 pm" in preview["text"]
    student = await create_user()
    assert (
        await client.get(f"{API}/kb/documents/{doc['id']}/text", headers=h(student))
    ).status_code == 403
