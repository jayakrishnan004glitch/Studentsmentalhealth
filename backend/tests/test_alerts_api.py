"""Step 4: SOS, counsellor alerts, audit log, admin endpoints and RLS."""

import asyncpg

from tests.conftest import auth_header, make_token
from tests.test_migrations_rls import _as_authenticated
from tests.test_study_api import add_link, add_subject

API = "/api/v1"


def h(uid) -> dict[str, str]:
    return auth_header(make_token(uid))


async def alerts_for(raw_db: asyncpg.Connection, uid) -> list[asyncpg.Record]:
    return await raw_db.fetch("select * from public.alerts where student_id = $1 order by id", uid)


# ------------------------------------------------------------------ SOS


async def test_sos_raises_alert_and_confirms(client, raw_db, create_user) -> None:
    uid = await create_user()  # not consented yet: SOS must still work
    resp = await client.post(f"{API}/sos", headers=h(uid))
    assert resp.status_code == 201
    support = resp.json()["support"]
    assert support["level"] == "urgent"
    assert support["title"] == "Your counsellor has been alerted"

    [alert] = await alerts_for(raw_db, uid)
    assert (alert["status"], list(alert["sources"]), alert["event_count"]) == (
        "open",
        ["sos"],
        1,
    )
    assert list(alert["categories"]) == ["student_request"]


async def test_repeat_events_attach_to_one_alert(client, raw_db, consented_student) -> None:
    uid = await consented_student()
    await client.post(f"{API}/sos", headers=h(uid))
    resp = await client.post(
        f"{API}/journal", headers=h(uid), json={"mood_score": 1, "note": "I want to kill myself"}
    )
    assert resp.json()["support"]["level"] == "urgent"
    await client.post(f"{API}/sos", headers=h(uid))

    [alert] = await alerts_for(raw_db, uid)
    assert alert["event_count"] == 3
    assert list(alert["sources"]) == ["journal", "sos"]
    assert set(alert["categories"]) == {"student_request", "suicidal_ideation"}
    events = await raw_db.fetchval(
        "select count(*) from public.safety_events where alert_id = $1", alert["id"]
    )
    assert events == 3


async def test_sos_is_students_only(client, create_user) -> None:
    counsellor = await create_user("counsellor")
    assert (await client.post(f"{API}/sos", headers=h(counsellor))).status_code == 403


# ------------------------------------------------------------------ counsellor queue


async def test_alerts_require_staff(client, create_user) -> None:
    student = await create_user()
    assert (await client.get(f"{API}/alerts", headers=h(student))).status_code == 403
    assert (await client.get(f"{API}/alerts")).status_code == 401


async def test_list_orders_open_first_and_shows_pseudonym(client, raw_db, create_user) -> None:
    counsellor = await create_user("counsellor")
    a, b = await create_user(), await create_user()
    await client.post(f"{API}/sos", headers=h(a))
    await client.post(f"{API}/sos", headers=h(b))
    first = (await alerts_for(raw_db, a))[0]["id"]
    await client.patch(
        f"{API}/alerts/{first}", headers=h(counsellor), json={"status": "acknowledged"}
    )

    items = (await client.get(f"{API}/alerts", headers=h(counsellor))).json()
    assert [i["status"] for i in items] == ["open", "acknowledged"]
    pseudonym_b = await raw_db.fetchval("select pseudonym from public.profiles where id = $1", b)
    assert items[0]["pseudonym"] == pseudonym_b
    assert "student_id" not in items[0] and "display_name" not in items[0]
    assert items[1]["acknowledged_by_name"] is None  # counsellor has no display name yet


async def test_detail_minimum_data_and_audit(client, raw_db, create_user, consented_student):
    counsellor = await create_user("counsellor")
    uid = await consented_student()
    await client.post(f"{API}/journal", headers=h(uid), json={"mood_score": 2, "note": "secret"})
    await client.post(f"{API}/questionnaires/phq9", headers=h(uid), json={"answers": [1] * 9})
    alert_id = (await alerts_for(raw_db, uid))[0]["id"]

    resp = await client.get(f"{API}/alerts/{alert_id}", headers=h(counsellor))
    assert resp.status_code == 200
    d = resp.json()
    assert d["contact"] is None  # no counsellor_contact consent
    assert len(d["mood_days"]) == 14
    assert sum(day["entries"] for day in d["mood_days"]) == 1
    assert "secret" not in resp.text  # journal text never leaves the student
    [s] = d["screenings"]
    assert (s["short_name"], s["item9_flag"], s["max_level"]) == ("PHQ-9", True, 4)
    assert [e["source"] for e in d["events"]] == ["questionnaire"]

    audit = await raw_db.fetchrow(
        "select actor_id, action, target_type, target_id from public.audit_log"
    )
    assert tuple(audit.values()) == (counsellor, "alert.viewed", "alert", str(alert_id))


async def test_contact_shown_only_with_consent(client, raw_db, create_user) -> None:
    counsellor = await create_user("counsellor")
    uid = await create_user()
    await raw_db.execute("update public.profiles set display_name = 'Asha' where id = $1", uid)
    await raw_db.execute(
        "insert into public.consents (user_id, kind, granted, policy_version) "
        "values ($1, 'counsellor_contact', true, 'test-v1')",
        uid,
    )
    await client.post(f"{API}/sos", headers=h(uid))
    alert_id = (await alerts_for(raw_db, uid))[0]["id"]
    d = (await client.get(f"{API}/alerts/{alert_id}", headers=h(counsellor))).json()
    assert d["contact"] == {"display_name": "Asha", "email": f"{uid}@example.edu"}


async def test_status_transitions(client, raw_db, create_user) -> None:
    counsellor = await create_user("counsellor")
    uid = await create_user()
    await client.post(f"{API}/sos", headers=h(uid))
    alert_id = (await alerts_for(raw_db, uid))[0]["id"]
    url = f"{API}/alerts/{alert_id}"

    r = await client.patch(url, headers=h(counsellor), json={"status": "acknowledged"})
    assert r.status_code == 200 and r.json()["status"] == "acknowledged"
    again = await client.patch(url, headers=h(counsellor), json={"status": "acknowledged"})
    assert again.status_code == 409

    # A new event after acknowledging re-opens the same alert.
    await client.post(f"{API}/sos", headers=h(uid))
    [alert] = await alerts_for(raw_db, uid)
    assert (alert["status"], alert["event_count"]) == ("open", 2)

    r = await client.patch(
        url, headers=h(counsellor), json={"status": "resolved", "note": "  Met in person.  "}
    )
    assert r.json()["status"] == "resolved"
    assert r.json()["resolution_note"] == "Met in person."
    assert (
        await client.patch(url, headers=h(counsellor), json={"status": "resolved"})
    ).status_code == 409
    assert (
        await client.patch(url, headers=h(counsellor), json={"status": "open"})
    ).status_code == 422

    actions = [
        r["action"] for r in await raw_db.fetch("select action from public.audit_log order by id")
    ]
    assert actions == ["alert.acknowledged", "alert.resolved"]

    # After resolving, the next event starts a fresh alert.
    await client.post(f"{API}/sos", headers=h(uid))
    assert [a["status"] for a in await alerts_for(raw_db, uid)] == ["resolved", "open"]
    resolved = (await client.get(f"{API}/alerts?view=resolved", headers=h(counsellor))).json()
    assert [a["id"] for a in resolved] == [alert_id]


async def test_missing_alert_404(client, create_user) -> None:
    counsellor = await create_user("counsellor")
    assert (await client.get(f"{API}/alerts/999", headers=h(counsellor))).status_code == 404
    r = await client.patch(
        f"{API}/alerts/999", headers=h(counsellor), json={"status": "acknowledged"}
    )
    assert r.status_code == 404


# ------------------------------------------------------------------ admin


async def test_admin_users_and_role_change(client, raw_db, create_user) -> None:
    admin = await create_user("admin")
    student = await create_user()
    counsellor = await create_user("counsellor")
    assert (await client.get(f"{API}/admin/users", headers=h(counsellor))).status_code == 403

    found = (
        await client.get(f"{API}/admin/users", headers=h(admin), params={"q": str(student)[:8]})
    ).json()
    assert [u["id"] for u in found] == [str(student)]
    assert found[0]["email"] == f"{student}@example.edu"
    # LIKE wildcards in the search are literal.
    assert (
        await client.get(f"{API}/admin/users", headers=h(admin), params={"q": "%"})
    ).json() == []

    r = await client.patch(
        f"{API}/admin/users/{student}", headers=h(admin), json={"role": "counsellor"}
    )
    assert r.status_code == 200 and r.json()["role"] == "counsellor"
    audit = await raw_db.fetchrow("select action, detail from public.audit_log")
    assert audit["action"] == "user.role_changed"
    assert '"to": "counsellor"' in audit["detail"]

    own = await client.patch(
        f"{API}/admin/users/{admin}", headers=h(admin), json={"role": "student"}
    )
    assert own.status_code == 409
    counsellors = (
        await client.get(f"{API}/admin/users", headers=h(admin), params={"role": "counsellor"})
    ).json()
    assert {u["id"] for u in counsellors} == {str(student), str(counsellor)}


async def test_admin_study_search_includes_inactive_links(client, raw_db, create_user) -> None:
    admin = await create_user("admin")
    sid = await add_subject(raw_db, "2019", "CST201", "Data Structures", [("CSE", 3)])
    await add_subject(raw_db, "2019", "MAT203", "Discrete Maths", [("CSE", 3)])
    await add_link(raw_db, sid, "https://a.example/1")
    await add_link(raw_db, sid, "https://a.example/2", module=2, active=False)

    found = (
        await client.get(f"{API}/admin/study/subjects", headers=h(admin), params={"q": "data"})
    ).json()
    assert [(s["code"], s["link_count"]) for s in found] == [("CST201", 2)]
    links = (await client.get(f"{API}/admin/study/subjects/{sid}/links", headers=h(admin))).json()
    assert [(link["module"], link["active"]) for link in links] == [(None, True), (2, False)]
    missing = await client.get(f"{API}/admin/study/subjects/999/links", headers=h(admin))
    assert missing.status_code == 404


# ------------------------------------------------------------------ RLS


async def test_rls_alerts_staff_only_and_audit_hidden(client, raw_db, create_user) -> None:
    student, counsellor = await create_user(), await create_user("counsellor")
    await client.post(f"{API}/sos", headers=h(student))
    await raw_db.execute(
        "insert into public.audit_log (actor_id, action, target_type, target_id) "
        "values ($1, 'alert.viewed', 'alert', '1')",
        counsellor,
    )
    counts = {}
    for who in (student, counsellor):
        async with raw_db.transaction():
            await _as_authenticated(raw_db, who)
            counts[who] = (
                await raw_db.fetchval("select count(*) from public.alerts"),
                await raw_db.fetchval("select count(*) from public.audit_log"),
            )
    assert counts[student] == (0, 0)  # students never see alerts, even their own
    assert counts[counsellor] == (1, 0)  # staff read alerts (Realtime); audit stays hidden
