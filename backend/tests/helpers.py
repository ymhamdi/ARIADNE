"""Shared test helpers for WaselCare backend test suites."""

from uuid import UUID

from app.shared.enums import ActorRole


def auth_headers(
    token: str,
    *,
    role: ActorRole | None = None,
    org_id: UUID | None = None,
) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if role is not None:
        headers["X-Active-Role"] = role.value
    if org_id is not None:
        headers["X-Organization-Id"] = str(org_id)
    return headers
