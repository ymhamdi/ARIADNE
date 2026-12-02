"""FastAPI routes for `documents` private vault, downloads, and fact reviews."""

import re
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile

from app.core.dependencies import get_actor_context
from app.modules.documents.dependencies import (
    get_documents_policy_engine,
    get_documents_service,
)
from app.modules.documents.schemas import (
    DocumentDTO,
    DocumentUploadResponseDTO,
    ExtractedFactDTO,
    ExtractedFactWithValueDTO,
    FactReviewCreate,
)
from app.modules.documents.service import DocumentVaultService
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import DataCategory, DocumentType
from app.shared.schemas import ActorContext, PaginatedResponse

router = APIRouter(tags=["documents"])

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_download_filename(title: str, mime_type: str) -> str:
    ext = {
        "application/pdf": "pdf",
        "image/png": "png",
        "image/jpeg": "jpg",
    }.get(mime_type, "bin")
    cleaned = _SAFE_FILENAME_RE.sub("_", title).strip("._") or "document"
    if not cleaned.lower().endswith(f".{ext}"):
        return f"{cleaned}.{ext}"
    return cleaned


@router.post(
    "/patients/{patient_id}/documents",
    response_model=DocumentUploadResponseDTO,
    status_code=202,
)
def upload_patient_document(
    patient_id: UUID,
    file: Annotated[UploadFile, File(...)],
    document_type: Annotated[DocumentType, Form()] = DocumentType.OTHER,
    title: Annotated[str | None, Form()] = None,
    document_date: Annotated[date | None, Form()] = None,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_documents_policy_engine),
    service: DocumentVaultService = Depends(get_documents_service),
) -> DocumentUploadResponseDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="documents.write",
        categories={DataCategory.DOCUMENTS},
        resource_type="document",
    )
    content = file.file.read()
    resolved_title = title or file.filename or "Untitled document"
    return service.upload_document(
        patient_id,
        content=content,
        declared_mime=file.content_type,
        title=resolved_title,
        document_type=document_type,
        document_date=document_date,
        actor=actor,
    )


@router.get(
    "/patients/{patient_id}/documents",
    response_model=PaginatedResponse[DocumentDTO],
)
def list_patient_documents(
    patient_id: UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_documents_policy_engine),
    service: DocumentVaultService = Depends(get_documents_service),
) -> PaginatedResponse[DocumentDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="documents.read",
        categories={DataCategory.DOCUMENTS},
        resource_type="document",
    )
    return service.list_patient_documents(patient_id, limit=limit, offset=offset)


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_documents_policy_engine),
    service: DocumentVaultService = Depends(get_documents_service),
) -> Response:
    doc = service.get_document(document_id)
    policy.authorize(
        actor,
        patient_id=doc.patient_id,
        action="documents.download",
        categories={DataCategory.DOCUMENTS},
        resource_type="document",
        resource_id=str(document_id),
    )
    doc_dto, content = service.download_document(document_id, actor=actor)
    filename = _safe_download_filename(doc_dto.title, doc_dto.mime_type)
    return Response(
        content=content,
        media_type=doc_dto.mime_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get(
    "/documents/{document_id}/extractions",
    response_model=PaginatedResponse[ExtractedFactDTO],
)
def list_document_extractions(
    document_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_documents_policy_engine),
    service: DocumentVaultService = Depends(get_documents_service),
) -> PaginatedResponse[ExtractedFactDTO]:
    doc = service.get_document(document_id)
    policy.authorize(
        actor,
        patient_id=doc.patient_id,
        action="documents.read",
        categories={DataCategory.DOCUMENTS},
        resource_type="extracted_fact",
        resource_id=str(document_id),
    )
    return service.list_document_extractions(document_id, limit=limit, offset=offset)


@router.post(
    "/extractions/{fact_id}/review",
    response_model=ExtractedFactWithValueDTO,
)
def review_extracted_fact(
    fact_id: UUID,
    payload: FactReviewCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_documents_policy_engine),
    service: DocumentVaultService = Depends(get_documents_service),
) -> ExtractedFactWithValueDTO:
    fact = service.get_extracted_fact(fact_id)
    doc = service.get_document(fact.document_id)
    policy.authorize(
        actor,
        patient_id=doc.patient_id,
        action="documents.fact.review",
        categories={DataCategory.DOCUMENTS},
        resource_type="extracted_fact",
        resource_id=str(fact_id),
    )
    return service.review_extracted_fact(fact_id, payload, actor=actor)
