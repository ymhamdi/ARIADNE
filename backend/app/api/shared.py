"""Data shared with the signed-in doctor or caregiver (docs/API.md §9).

Every endpoint first runs ``sharing_service.ensure_grantee`` (doctor or caregiver, doctors
verified — refusals audited), then the ``services.access`` helper that re-evaluates the grant on
this very request (revocation and expiry take effect immediately) and audits the read or denial.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response

from app.api.deps import ClientIP, CurrentUser, DbSession
from app.models.records import CarePlan, MedicalDocument
from app.models.system import AuditLog
from app.models.user import User
from app.schemas.admin import AuditLogOut
from app.schemas.care import CarePlanCreate, CarePlanOut, FollowUpOut
from app.schemas.documents import DocumentDetailOut, DocumentOut
from app.schemas.preparations import PreparationOut
from app.schemas.sharing import SharedPatientDetail, SharedPatientSummary
from app.services import document_service, sharing_service
from app.services.audit import AuditAction
from app.services.document_service import Disposition

router = APIRouter(prefix="/shared", tags=["shared"])


def _grantee(action: str) -> Callable[..., User]:
    def dependency(user: CurrentUser, db: DbSession, ip: ClientIP) -> User:
        return sharing_service.ensure_grantee(db, user, action=action, ip_address=ip)

    return dependency


PatientListViewer = Annotated[User, Depends(_grantee(sharing_service.ACTION_SHARED_PATIENT_LIST))]
PatientViewer = Annotated[User, Depends(_grantee(AuditAction.SHARED_PATIENT_VIEW))]
DocumentViewer = Annotated[User, Depends(_grantee(AuditAction.SHARED_DOCUMENT_VIEW))]
DocumentDownloader = Annotated[User, Depends(_grantee(AuditAction.SHARED_DOCUMENT_DOWNLOAD))]
PreparationViewer = Annotated[User, Depends(_grantee(AuditAction.SHARED_PREPARATION_VIEW))]
FollowUpViewer = Annotated[User, Depends(_grantee(AuditAction.SHARED_FOLLOWUP_VIEW))]
CarePlanAuthor = Annotated[User, Depends(_grantee(AuditAction.SHARED_CAREPLAN_CREATE))]
HistoryViewer = Annotated[User, Depends(_grantee(sharing_service.ACTION_ACCESS_HISTORY))]

_FILE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Fichier original déchiffré (nécessite can_download)",
        "content": {mime: {} for mime in document_service.ALLOWED_EXTENSIONS},
    }
}


@router.get(
    "/patients",
    response_model=list[SharedPatientSummary],
    summary="Patients ayant un accès actif à mon intention",
)
def list_patients(db: DbSession, user: PatientListViewer) -> list[SharedPatientSummary]:
    return sharing_service.list_shared_patients(db, user)


@router.get("/patients/{patient_id}", response_model=SharedPatientDetail, summary="Patient")
def get_patient(
    patient_id: int, db: DbSession, user: PatientViewer, ip: ClientIP
) -> SharedPatientDetail:
    return sharing_service.shared_patient_detail(db, user, patient_id, ip_address=ip)


@router.get(
    "/patients/{patient_id}/documents",
    response_model=list[DocumentOut],
    summary="Documents partagés",
)
def list_patient_documents(
    patient_id: int, db: DbSession, user: PatientViewer, ip: ClientIP
) -> list[MedicalDocument]:
    return sharing_service.shared_documents(db, user, patient_id, ip_address=ip)


@router.get(
    "/documents/{document_id}", response_model=DocumentDetailOut, summary="Document partagé"
)
def get_document(
    document_id: int, db: DbSession, user: DocumentViewer, ip: ClientIP
) -> MedicalDocument:
    return sharing_service.shared_document(db, user, document_id, ip_address=ip)


@router.get(
    "/documents/{document_id}/file",
    response_class=Response,
    responses=_FILE_RESPONSES,
    summary="Télécharger le fichier original (si autorisé)",
)
def download_document_file(
    document_id: int,
    db: DbSession,
    user: DocumentDownloader,
    ip: ClientIP,
    disposition: Disposition = "inline",
) -> Response:
    document, content = sharing_service.shared_document_file(db, user, document_id, ip_address=ip)
    return document_service.file_response(document, content, disposition)


@router.get(
    "/patients/{patient_id}/preparations",
    response_model=list[PreparationOut],
    summary="Préparations de consultation partagées (finalisées uniquement)",
)
def list_patient_preparations(
    patient_id: int, db: DbSession, user: PatientViewer, ip: ClientIP
) -> list[PreparationOut]:
    return sharing_service.shared_preparations(db, user, patient_id, ip_address=ip)


@router.get(
    "/preparations/{preparation_id}",
    response_model=PreparationOut,
    summary="Préparation partagée",
)
def get_preparation(
    preparation_id: int, db: DbSession, user: PreparationViewer, ip: ClientIP
) -> PreparationOut:
    return sharing_service.shared_preparation(db, user, preparation_id, ip_address=ip)


@router.get(
    "/patients/{patient_id}/followup",
    response_model=FollowUpOut,
    summary="Suivi partagé (consultations, consignes, rendez-vous)",
)
def get_followup(patient_id: int, db: DbSession, user: FollowUpViewer, ip: ClientIP) -> FollowUpOut:
    return sharing_service.shared_followup(db, user, patient_id, ip_address=ip)


@router.post(
    "/patients/{patient_id}/care-plans",
    response_model=CarePlanOut,
    status_code=201,
    summary="Ajouter une consigne de suivi (médecin autorisé)",
)
def create_care_plan(
    patient_id: int, data: CarePlanCreate, db: DbSession, user: CarePlanAuthor, ip: ClientIP
) -> CarePlan:
    return sharing_service.add_care_plan(db, user, patient_id, data, ip_address=ip)


@router.get(
    "/access-history",
    response_model=list[AuditLogOut],
    summary="Mes accès (200 derniers, du plus récent au plus ancien)",
)
def access_history(db: DbSession, user: HistoryViewer) -> list[AuditLog]:
    return sharing_service.access_history(db, user)
