"""Coordinator (counsellor) sign-up: trigger, request API, admin approval."""

import json
import uuid

import asyncpg

from tests.conftest import auth_header, make_token
from tests.test_migrations_rls import _as_authenticated

API = "/api/v1"


def h(uid) -> dict[str, str]:
    return auth_header(make_token(uid))


async def signup(raw_db: asyncpg.Connection, meta: dict | None) -> uuid.UUID:
    """What Supabase Auth does on sign-up, including user metadata."""
    uid = uuid.uuid4()
    await raw_db.execute(
        "insert into auth.users (id, email, raw_user_meta_data) values ($1, $2, $3::jsonb)",
        uid,
        f"{uid}@college.edu",
        json.dumps(meta) if meta is not None else None,
    )
    return uid


async def test_portal_signup_creates_pending_request(client, raw_db) -> None:
    uid = await signup(
        raw_db,
        {
            "staff_request": {
                "full_name": "  Dr. Meera Nair ",
                "designation": "Wellness coordinator",
                "department": "",
            }
        },
    )
    role = await raw_db.fetchval("select role from public.profiles where id = $1", uid)
    assert role == "student"  # no access until an admin approves

    mine = (await client.get(f"{API}/staff-requests/me", headers=h(uid))).json()
    assert (mine["full_name"], mine["department"], mine["status"]) == (
        "Dr. Meera Nair",
        None,
        "pending",
    )
    # Still no access to student data.
    assert (await client.get(f"{API}/alerts", headers=h(uid))).status_code == 403


async def test_signup_metadata_never_breaks_signup(raw_db) -> None:
    for meta in (
        None,
        {"staff_request": "nonsense"},
        {"staff_request": {"full_name": "x" * 500, "designation": "y" * 500}},
        {"staff_request": {"full_name": "No designation"}},
        {"role": "admin"},  # metadata can never grant a role
    ):
        uid = await signup(raw_db, meta)
        assert await raw_db.fetchval("select role from public.profiles where id = $1", uid) == (
            "student"
        )
    names = [
        len(r["full_name"])
        for r in await raw_db.fetch("select full_name from public.staff_requests")
    ]
    assert names == [80]  # only the long one became a (trimmed) request


async def test_request_from_existing_account(client, create_user) -> None:
    uid = await create_user()
    assert (await client.get(f"{API}/staff-requests/me", headers=h(uid))).json() is None
    body = {"full_name": "Anil", "designation": "Student counsellor", "department": "CSE"}
    r = await client.post(f"{API}/staff-requests", headers=h(uid), json=body)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    again = await client.post(f"{API}/staff-requests", headers=h(uid), json=body)
    assert again.status_code == 409

    counsellor = await create_user("counsellor")
    staff = await client.post(f"{API}/staff-requests", headers=h(counsellor), json=body)
    assert staff.status_code == 409


async def test_admin_approves_and_rejects(client, raw_db, create_user) -> None:
    admin = await create_user("admin")
    a = await signup(raw_db, {"staff_request": {"full_name": "Asha", "designation": "Counsellor"}})
    b = await signup(raw_db, {"staff_request": {"full_name": "Bala", "designation": "Warden"}})
    assert (await client.get(f"{API}/admin/staff-requests", headers=h(a))).status_code == 403

    pending = (await client.get(f"{API}/admin/staff-requests", headers=h(admin))).json()
    assert [(p["full_name"], p["email"]) for p in pending] == [
        ("Asha", f"{a}@college.edu"),
        ("Bala", f"{b}@college.edu"),
    ]
    ra, rb = pending[0]["id"], pending[1]["id"]

    ok = await client.patch(
        f"{API}/admin/staff-requests/{ra}", headers=h(admin), json={"decision": "approved"}
    )
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    profile = await raw_db.fetchrow(
        "select role, display_name from public.profiles where id = $1", a
    )
    assert (profile["role"], profile["display_name"]) == ("counsellor", "Asha")
    assert (await client.get(f"{API}/alerts", headers=h(a))).status_code == 200

    no = await client.patch(
        f"{API}/admin/staff-requests/{rb}", headers=h(admin), json={"decision": "rejected"}
    )
    assert no.json()["status"] == "rejected"
    assert await raw_db.fetchval("select role from public.profiles where id = $1", b) == "student"

    twice = await client.patch(
        f"{API}/admin/staff-requests/{ra}", headers=h(admin), json={"decision": "rejected"}
    )
    assert twice.status_code == 409
    bad = await client.patch(
        f"{API}/admin/staff-requests/{ra}", headers=h(admin), json={"decision": "pending"}
    )
    assert bad.status_code == 422

    actions = [
        r["action"] for r in await raw_db.fetch("select action from public.audit_log order by id")
    ]
    assert actions == ["staff_request.approved", "staff_request.rejected"]
    rejected = (
        await client.get(
            f"{API}/admin/staff-requests", headers=h(admin), params={"status": "rejected"}
        )
    ).json()
    assert [r["full_name"] for r in rejected] == ["Bala"]

    # A rejected applicant may ask again.
    again = await client.post(
        f"{API}/staff-requests",
        headers=h(b),
        json={"full_name": "Bala", "designation": "Student counsellor"},
    )
    assert again.status_code == 201


async def test_rls_staff_requests_read_own_only(raw_db) -> None:
    a = await signup(raw_db, {"staff_request": {"full_name": "A", "designation": "C"}})
    await signup(raw_db, {"staff_request": {"full_name": "B", "designation": "C"}})
    async with raw_db.transaction():
        await _as_authenticated(raw_db, a)
        owners = {
            r["user_id"] for r in await raw_db.fetch("select user_id from public.staff_requests")
        }
    assert owners == {a}


async def test_student_signup_fills_profile_from_metadata(raw_db) -> None:
    uid = await signup(raw_db, {"display_name": "  Asha K ", "department": "CSE", "year": "3"})
    p = await raw_db.fetchrow(
        "select role, display_name, department, year from public.profiles where id = $1", uid
    )
    assert tuple(p) == ("student", "Asha K", "CSE", 3)
    # Bad values are ignored, never fatal; role is never taken from metadata.
    uid2 = await signup(
        raw_db, {"display_name": "x" * 99, "year": "9", "department": "", "role": "admin"}
    )
    p2 = await raw_db.fetchrow(
        "select role, display_name, department, year from public.profiles where id = $1", uid2
    )
    assert (p2["role"], len(p2["display_name"]), p2["department"], p2["year"]) == (
        "student",
        50,
        None,
        None,
    )
