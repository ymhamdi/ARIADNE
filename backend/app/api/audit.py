"""The signed-in user's access log."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, PageParams
from app.schemas.admin import AuditLogOut
from app.schemas.common import Page
from app.services import user_service

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get(
    "/mine",
    response_model=Page[AuditLogOut],
    summary="Événements concernant mes données ou effectués par moi",
)
def my_audit(user: CurrentUser, db: DbSession, page: PageParams) -> Page[AuditLogOut]:
    return user_service.my_audit_page(db, user, limit=page.limit, offset=page.offset)
