"""Student sign-up approval: pending by default, coordinator decides, app is told."""

from tests.conftest import auth_header, make_token
from tests.test_migrations_rls import _as_authenticated

API = "/api/v1"


def h(uid) -> dict[str, str]:
    return auth_header(make_token(uid))


async def consent(raw_db, uid, settings) -> None:
    await raw_db.execute(
        "insert into public.consents (user_id, kind, granted, policy_version) "
        "values ($1, 'terms', true, $2)",
        uid,
        settings.current_policy_version,
    )


async def test_new_student_waits_for_approval(client, raw_db, create_user, settings) -> None:
    student = await create_user(approved=False)
    await consent(raw_db, student, settings)
    me = (await client.get(f"{API}/me", headers=h(student))).json()
    assert me["approval"] == "pending"
    r = await client.post(f"{API}/journal", headers=h(student), json={"mood_score": 3})
    assert r.status_code == 403 and r.json()["detail"] == "Account awaiting approval"
    # Asking for help still works while pending.
    assert (await client.post(f"{API}/sos", headers=h(student))).status_code == 201

    counsellor = await create_user("counsellor")
    await raw_db.execute(
        "update public.profiles set display_name = 'Jk', department = 'CSE', year = 3 "
        "where id = $1",
        student,
    )
    pending = (await client.get(f"{API}/approvals", headers=h(counsellor))).json()
    assert [(p["display_name"], p["department"], p["year"]) for p in pending] == [("Jk", "CSE", 3)]
    assert pending[0]["email"] == f"{student}@example.edu"

    ok = await client.patch(
        f"{API}/approvals/{student}", headers=h(counsellor), json={"decision": "approved"}
    )
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    assert (await client.get(f"{API}/me", headers=h(student))).json()["approval"] == "approved"
    r = await client.post(f"{API}/journal", headers=h(student), json={"mood_score": 3})
    assert r.status_code == 201
    assert (await client.get(f"{API}/approvals", headers=h(counsellor))).json() == []
    audit = await raw_db.fetchval("select action from public.audit_log order by id desc limit 1")
    assert audit == "signup.approved"


async def test_reject_and_permissions(client, raw_db, create_user, settings) -> None:
    student = await create_user(approved=False)
    await consent(raw_db, student, settings)
    other = await create_user()
    admin = await create_user("admin")
    assert (await client.get(f"{API}/approvals", headers=h(other))).status_code == 403

    r = await client.patch(
        f"{API}/approvals/{student}", headers=h(admin), json={"decision": "rejected"}
    )
    assert r.json()["status"] == "rejected"
    assert (await client.get(f"{API}/me", headers=h(student))).json()["approval"] == "rejected"
    r = await client.post(f"{API}/journal", headers=h(student), json={"mood_score": 3})
    assert r.json()["detail"] == "Account not approved"
    again = await client.patch(
        f"{API}/approvals/{student}", headers=h(admin), json={"decision": "rejected"}
    )
    assert again.status_code == 409
    missing = await client.patch(
        f"{API}/approvals/{other}", headers=h(admin), json={"decision": "approved"}
    )
    assert missing.status_code == 404  # existing accounts have no request


async def test_trigger_and_rls(raw_db, create_user) -> None:
    student = await create_user(approved=False)
    coord = await raw_db.fetchval(
        "insert into auth.users (id, email, raw_user_meta_data) values (gen_random_uuid(), "
        '\'c@x.edu\', \'{"staff_request": {"full_name": "C", "designation": "D"}}\') '
        "returning id"
    )
    rows = {r["user_id"] for r in await raw_db.fetch("select user_id from public.signup_requests")}
    assert rows == {student}  # coordinator sign-ups use staff_requests instead
    counsellor = await create_user("counsellor")
    for who, expected in ((student, 1), (coord, 0), (counsellor, 1)):
        async with raw_db.transaction():
            await _as_authenticated(raw_db, who)
            assert await raw_db.fetchval("select count(*) from public.signup_requests") == expected
