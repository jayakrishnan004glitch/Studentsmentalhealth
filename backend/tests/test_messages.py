"""Student <-> coordinator messages and student records."""

from tests.conftest import auth_header, make_token

API = "/api/v1"


def h(uid) -> dict[str, str]:
    return auth_header(make_token(uid))


async def named_student(raw_db, consented_student, name="Asha", dept="CSE", year=3):
    uid = await consented_student()
    await raw_db.execute(
        "update public.profiles set display_name = $1, department = $2, year = $3 where id = $4",
        name,
        dept,
        year,
        uid,
    )
    return uid


async def test_conversation_both_ways_with_unread(
    client, raw_db, create_user, consented_student
) -> None:
    student = await named_student(raw_db, consented_student)
    coord = await create_user("counsellor")
    await raw_db.execute(
        "update public.profiles set display_name = 'Ms Coord' where id = $1", coord
    )

    assert (await client.get(f"{API}/me/messages", headers=h(student))).json() == []
    r = await client.post(
        f"{API}/me/messages", headers=h(student), json={"body": "  Can I get extra time?  "}
    )
    assert r.status_code == 201
    assert r.json()["message"]["body"] == "Can I get extra time?" and r.json()["support"] is None

    [t] = (await client.get(f"{API}/messages/threads", headers=h(coord))).json()
    assert (t["name"], t["unread"], t["last_message"]) == ("Asha", 1, "Can I get extra time?")
    msgs = (await client.get(f"{API}/messages/threads/{student}", headers=h(coord))).json()
    assert [m["from_staff"] for m in msgs] == [False]
    # Opening the thread marks it read for staff.
    assert (await client.get(f"{API}/messages/threads", headers=h(coord))).json()[0]["unread"] == 0

    sent = await client.post(
        f"{API}/messages/threads/{student}", headers=h(coord), json={"body": "Yes, see me at 2."}
    )
    assert sent.json()["message"]["sender_name"] == "Ms Coord"
    assert (await client.get(f"{API}/me/messages/unread", headers=h(student))).json() == {
        "unread": 1
    }
    mine = (await client.get(f"{API}/me/messages", headers=h(student))).json()
    assert [(m["from_staff"], m["body"]) for m in mine] == [
        (False, "Can I get extra time?"),
        (True, "Yes, see me at 2."),
    ]
    assert (await client.get(f"{API}/me/messages/unread", headers=h(student))).json() == {
        "unread": 0
    }


async def test_crisis_message_alerts_and_shows_support(
    client, raw_db, create_user, consented_student
) -> None:
    student = await named_student(raw_db, consented_student)
    r = await client.post(
        f"{API}/me/messages", headers=h(student), json={"body": "I want to end my life"}
    )
    body = r.json()
    assert body["message"]["flagged"] is True and body["support"]["level"] == "urgent"
    alert = await raw_db.fetchrow(
        "select sources from public.alerts where student_id = $1", student
    )
    assert list(alert["sources"]) == ["chat"]


async def test_coordinator_can_start_a_thread_and_permissions(
    client, raw_db, create_user, consented_student
) -> None:
    student = await named_student(raw_db, consented_student)
    other = await named_student(raw_db, consented_student, name="Bala")
    coord = await create_user("admin")
    r = await client.post(
        f"{API}/messages/threads/{student}", headers=h(coord), json={"body": "Hello Asha"}
    )
    assert r.status_code == 201
    # Students cannot use staff endpoints or read others' threads.
    assert (await client.get(f"{API}/messages/threads", headers=h(other))).status_code == 403
    assert (
        await client.get(f"{API}/messages/threads/{student}", headers=h(other))
    ).status_code == 403
    assert (await client.get(f"{API}/me/messages", headers=h(other))).json() == []
    assert (
        await client.post(f"{API}/messages/threads/{coord}", headers=h(coord), json={"body": "x"})
    ).status_code == 404  # not a student
    pending = await create_user(approved=False)
    assert (await client.get(f"{API}/me/messages", headers=h(pending))).status_code == 403


async def test_student_records(client, raw_db, create_user, consented_student) -> None:
    asha = await named_student(raw_db, consented_student)
    await named_student(raw_db, consented_student, name="Ece kid", dept="ECE", year=2)
    coord = await create_user("counsellor")
    await raw_db.execute(
        "insert into public.mood_logs (user_id, mood_score, note) values ($1, 1, 'private')", asha
    )

    rows = (await client.get(f"{API}/students", headers=h(coord), params={"q": "ash"})).json()
    assert [r["name"] for r in rows] == ["Asha"]
    ece = (
        await client.get(f"{API}/students", headers=h(coord), params={"department": "ece"})
    ).json()
    assert [r["name"] for r in ece] == ["Ece kid"]

    rec = await client.get(f"{API}/students/{asha}", headers=h(coord))
    assert rec.status_code == 200
    data = rec.json()
    assert (data["name"], data["department"], data["approval"]) == ("Asha", "CSE", "approved")
    assert "academics" in data and "private" not in rec.text  # no wellbeing data
    audit = await raw_db.fetchval("select action from public.audit_log order by id desc limit 1")
    assert audit == "student.viewed"
    assert (await client.get(f"{API}/students", headers=h(asha))).status_code == 403
