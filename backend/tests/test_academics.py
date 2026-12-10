"""Academics: courses, attendance, exams/timetable, marks, notices, student view."""

from datetime import date, timedelta

from tests.conftest import auth_header, make_token

API = "/api/v1"


def h(uid) -> dict[str, str]:
    return auth_header(make_token(uid))


async def student(raw_db, consented_student, name, dept="cse", year=3):
    uid = await consented_student()
    await raw_db.execute(
        "update public.profiles set display_name = $1, department = $2, year = $3 where id = $4",
        name,
        dept,
        year,
        uid,
    )
    return uid


async def setup(client, raw_db, create_user, consented_student):
    staff = await create_user("counsellor")
    asha = await student(raw_db, consented_student, "Asha", dept=" cse ")
    bala = await student(raw_db, consented_student, "Bala", dept="CSE")
    await student(raw_db, consented_student, "Other year", year=2)
    r = await client.post(
        f"{API}/academics/courses",
        headers=h(staff),
        json={"code": "cst301", "name": "Formal Languages", "department": "cse", "year": 3},
    )
    assert r.status_code == 201, r.text
    course = r.json()
    assert (course["code"], course["department"], course["students"]) == ("CST301", "CSE", 2)
    return staff, asha, bala, course


async def test_attendance_flow(client, raw_db, create_user, consented_student) -> None:
    staff, asha, bala, course = await setup(client, raw_db, create_user, consented_student)
    url = f"{API}/academics/courses/{course['id']}/attendance"
    today = date.today()
    for i, present in enumerate([[asha, bala], [asha], [asha], [asha]]):
        r = await client.post(
            url,
            headers=h(staff),
            json={"held_on": str(today - timedelta(days=i)), "present": [str(p) for p in present]},
        )
        assert r.status_code == 201
    # Re-saving the same date/period replaces it rather than duplicating.
    await client.post(url, headers=h(staff), json={"held_on": str(today), "present": [str(asha)]})
    roster = (
        await client.get(f"{API}/academics/courses/{course['id']}/roster", headers=h(staff))
    ).json()
    pct = {r["name"]: (r["attended"], r["total"], r["attendance_pct"]) for r in roster}
    assert pct == {"Asha": (4, 4, 100.0), "Bala": (0, 4, 0.0)}

    future = await client.post(
        url, headers=h(staff), json={"held_on": str(today + timedelta(days=1)), "present": []}
    )
    assert future.status_code == 422
    outsider = await create_user()
    bad = await client.post(
        url, headers=h(staff), json={"held_on": str(today), "present": [str(outsider)]}
    )
    assert bad.status_code == 422

    overview = (await client.get(f"{API}/academics/overview", headers=h(staff))).json()
    assert (overview["courses"], overview["below_75"]) == (1, 1)

    mine = (await client.get(f"{API}/me/academics", headers=h(bala))).json()
    assert mine["attendance"] == [
        {
            "course_id": course["id"],
            "code": "CST301",
            "name": "Formal Languages",
            "attended": 0,
            "total": 4,
            "attendance_pct": 0.0,
        }
    ]


async def test_exam_timetable_marks_and_results(
    client, raw_db, create_user, consented_student
) -> None:
    staff, asha, bala, course = await setup(client, raw_db, create_user, consented_student)
    day = date.today() + timedelta(days=7)
    r = await client.post(
        f"{API}/academics/exams",
        headers=h(staff),
        json={
            "course_id": course["id"],
            "title": "Series Test 1",
            "max_marks": 50,
            "exam_date": str(day),
            "start_time": "09:30",
            "end_time": "11:00",
            "venue": "Room 204",
        },
    )
    assert r.status_code == 201, r.text
    exam = r.json()

    # Draft exams are invisible to students.
    mine = (await client.get(f"{API}/me/academics", headers=h(asha))).json()
    assert mine["timetable"] == [] and mine["notices"] == []

    pub = await client.patch(
        f"{API}/academics/exams/{exam['id']}", headers=h(staff), json={"published": True}
    )
    assert pub.json()["published"] is True
    mine = (await client.get(f"{API}/me/academics", headers=h(asha))).json()
    assert [e["title"] for e in mine["timetable"]] == ["Series Test 1"]
    assert mine["notices"][0]["title"] == "Exam scheduled: CST301 Series Test 1"
    assert "Room 204" in mine["notices"][0]["body"]

    marks_url = f"{API}/academics/exams/{exam['id']}/marks"
    too_high = await client.put(
        marks_url, headers=h(staff), json={"entries": [{"student_id": str(asha), "marks": 51}]}
    )
    assert too_high.status_code == 422
    saved = await client.put(
        marks_url,
        headers=h(staff),
        json={
            "entries": [
                {"student_id": str(asha), "marks": 42.5},
                {"student_id": str(bala), "absent": True},
            ]
        },
    )
    assert saved.json()["marks_entered"] == 2 and saved.json()["class_average"] == 42.5
    rows = (await client.get(marks_url, headers=h(staff))).json()
    assert {r["name"]: (r["marks"], r["absent"]) for r in rows} == {
        "Asha": (42.5, False),
        "Bala": (None, True),
    }

    # Unpublished results stay hidden.
    assert (await client.get(f"{API}/me/academics", headers=h(asha))).json()["marks"] == []
    res = await client.patch(
        f"{API}/academics/exams/{exam['id']}", headers=h(staff), json={"results_published": True}
    )
    assert res.json()["results_published"] is True
    mine = (await client.get(f"{API}/me/academics", headers=h(asha))).json()
    [m] = mine["marks"]
    assert (m["marks"], m["max_marks"], m["class_average"]) == (42.5, 50.0, 42.5)
    assert mine["notices"][0]["title"].startswith("Results published")
    # Each student sees only their own marks.
    [b] = (await client.get(f"{API}/me/academics", headers=h(bala))).json()["marks"]
    assert (b["marks"], b["absent"]) == (None, True)


async def test_results_need_timetable_and_permissions(
    client, raw_db, create_user, consented_student
) -> None:
    staff, asha, _, course = await setup(client, raw_db, create_user, consented_student)
    exam = (
        await client.post(
            f"{API}/academics/exams",
            headers=h(staff),
            json={
                "course_id": course["id"],
                "title": "Lab",
                "kind": "lab",
                "max_marks": 20,
                "exam_date": str(date.today()),
                "start_time": "11:00",
                "end_time": "10:00",
            },
        )
    ).json()
    assert "End time must be after start time" in str(exam)

    exam = (
        await client.post(
            f"{API}/academics/exams",
            headers=h(staff),
            json={
                "course_id": course["id"],
                "title": "Lab",
                "max_marks": 20,
                "exam_date": str(date.today()),
            },
        )
    ).json()
    r = await client.patch(
        f"{API}/academics/exams/{exam['id']}", headers=h(staff), json={"results_published": True}
    )
    assert r.status_code == 409
    for method, path in (
        ("get", "/academics/overview"),
        ("get", "/academics/courses"),
        ("post", "/academics/notices"),
    ):
        r = await client.request(method.upper(), f"{API}{path}", headers=h(asha), json={})
        assert r.status_code == 403, path
    dup = await client.post(
        f"{API}/academics/courses",
        headers=h(staff),
        json={"code": "CST301", "name": "x", "department": "CSE", "year": 3},
    )
    assert dup.status_code == 409


async def test_notices_target_class(client, raw_db, create_user, consented_student) -> None:
    staff = await create_user("admin")
    cse3 = await student(raw_db, consented_student, "A")
    ece2 = await student(raw_db, consented_student, "B", dept="ECE", year=2)
    for body in (
        {"title": "Holiday", "body": "College closed on Friday.", "kind": "event"},
        {"title": "CSE S5 lab", "body": "Bring record books.", "department": "cse", "year": 3},
        {"title": "ECE only", "body": "x", "department": "ECE", "kind": "urgent"},
    ):
        assert (
            await client.post(f"{API}/academics/notices", headers=h(staff), json=body)
        ).status_code == 201
    titles = lambda me: [n["title"] for n in me["notices"]]  # noqa: E731
    assert titles((await client.get(f"{API}/me/academics", headers=h(cse3))).json()) == [
        "CSE S5 lab",
        "Holiday",
    ]
    assert titles((await client.get(f"{API}/me/academics", headers=h(ece2))).json()) == [
        "ECE only",
        "Holiday",
    ]
    all_ = (await client.get(f"{API}/academics/notices", headers=h(staff))).json()
    assert len(all_) == 3
    r = await client.delete(f"{API}/academics/notices/{all_[0]['id']}", headers=h(staff))
    assert r.status_code == 204
