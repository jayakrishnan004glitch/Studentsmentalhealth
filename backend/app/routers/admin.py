"""Admin-only: user roles and the KTU study-link catalogue."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select, text

from app.core.deps import CurrentUser, DbSession, require_roles
from app.db.models import KtuSubject, Profile, StudyLink, UserRole
from app.schemas.alerts import AdminSubjectOut, AdminUserOut, RoleUpdate
from app.schemas.study import StudyLinkAdminOut
from app.services import audit

router = APIRouter(prefix="/admin", tags=["admin"])

Admin = Annotated[CurrentUser, Depends(require_roles(UserRole.admin))]

_USER_COLUMNS = """
    select p.id, u.email, p.role, p.display_name, p.pseudonym, p.created_at
    from public.profiles p join auth.users u on u.id = p.id
"""

_USER_BY_ID = text(_USER_COLUMNS + " where p.id = :id")

# Postgres LIKE uses backslash as its default escape character.
_USERS = text(
    _USER_COLUMNS
    + """
    where (cast(:q as text) is null
           or u.email ilike '%' || :q || '%'
           or p.pseudonym ilike '%' || :q || '%')
      and (cast(:role as text) is null or p.role = cast(:role as public.user_role))
    order by p.created_at desc
    limit :limit
    """
)


def _like_safe(q: str | None) -> str | None:
    q = (q or "").strip()
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") or None


@router.get("/users", response_model=list[AdminUserOut])
async def list_users(
    db: DbSession,
    admin: Admin,
    q: Annotated[str | None, Query(max_length=100)] = None,
    role: UserRole | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[AdminUserOut]:
    rows = await db.execute(
        _USERS, {"q": _like_safe(q), "role": role.value if role else None, "limit": limit}
    )
    return [AdminUserOut(**r._mapping) for r in rows]


@router.patch("/users/{user_id}", response_model=AdminUserOut)
async def set_role(user_id: UUID, body: RoleUpdate, db: DbSession, admin: Admin) -> AdminUserOut:
    if user_id == admin.profile.id:
        # Prevents an admin locking everyone (including themselves) out.
        raise HTTPException(status.HTTP_409_CONFLICT, detail="You cannot change your own role")
    profile = await db.get(Profile, user_id, with_for_update=True)
    if profile is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    old = profile.role
    if old != body.role:
        profile.role = body.role
        audit.record(
            db,
            admin.profile.id,
            "user.role_changed",
            "profile",
            user_id,
            {"from": old.value, "to": body.role.value},
        )
        await db.commit()
    row = (await db.execute(_USER_BY_ID, {"id": user_id})).one()
    return AdminUserOut(**row._mapping)


# ------------------------------------------------------------------ study catalogue


@router.get("/study/subjects", response_model=list[AdminSubjectOut])
async def search_subjects(
    db: DbSession,
    admin: Admin,
    q: Annotated[str | None, Query(max_length=100)] = None,
    scheme: Annotated[str | None, Query(pattern=r"^[0-9]{4}$")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AdminSubjectOut]:
    links = (
        select(func.count())
        .where(StudyLink.subject_id == KtuSubject.id)
        .correlate(KtuSubject)
        .scalar_subquery()
    )
    stmt = select(KtuSubject, links)
    like = _like_safe(q)
    if like:
        pattern = f"%{like}%"
        stmt = stmt.where(
            or_(
                KtuSubject.code.ilike(pattern, escape="\\"),
                KtuSubject.name.ilike(pattern, escape="\\"),
            )
        )
    if scheme:
        stmt = stmt.where(KtuSubject.scheme == scheme)
    rows = (
        await db.execute(stmt.order_by(KtuSubject.scheme.desc(), KtuSubject.code).limit(limit))
    ).all()
    return [
        AdminSubjectOut(id=s.id, scheme=s.scheme, code=s.code, name=s.name, link_count=n)
        for s, n in rows
    ]


@router.get("/study/subjects/{subject_id}/links", response_model=list[StudyLinkAdminOut])
async def subject_links(subject_id: int, db: DbSession, admin: Admin) -> list[StudyLinkAdminOut]:
    if await db.get(KtuSubject, subject_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Subject not found")
    links = (
        await db.scalars(
            select(StudyLink)
            .where(StudyLink.subject_id == subject_id)
            .order_by(StudyLink.module.asc().nulls_first(), StudyLink.id)
        )
    ).all()
    return [StudyLinkAdminOut.model_validate(link) for link in links]
