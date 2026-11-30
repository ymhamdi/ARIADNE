"""Medical documents of the signed-in patient (docs/API.md §5).

``POST /documents/{id}/summarize`` lives in ``api/document_ai.py`` (AI workstream).
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, Query, Request, Response, UploadFile
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.deps import ClientIP, DbSession, PatientUser
from app.models.enums import DocumentCategory
from app.models.records import MedicalDocument
from app.schemas.common import Title
from app.schemas.documents import DocumentDetailOut, DocumentOut, DocumentUpdate
from app.services import document_service
from app.services.document_service import Disposition, UploadForm

router = APIRouter(prefix="/documents", tags=["documents"])

_FILE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Fichier original déchiffré (PDF, JPEG, PNG ou WEBP)",
        "content": {mime: {} for mime in document_service.ALLOWED_EXTENSIONS},
    }
}


class _SizeCheckedUploadRoute(APIRoute):
    """Refuses an oversized upload from its declared ``Content-Length`` *before* FastAPI parses
    the multipart body (parsing, and spooling the file to disk, happens before dependencies such
    as authentication run). Bodies sent without ``Content-Length`` are cut by the route's
    ``max_body_size``; the exact per-file limit is enforced again while the file is read."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def size_checked_handler(request: Request) -> Response:
            document_service.check_declared_upload_size(request.headers.get("content-length"))
            try:
                return await handler(request)
            except StarletteHTTPException as exc:
                if exc.status_code == 413:
                    raise document_service.file_too_large_error() from exc
                raise

        return size_checked_handler


@router.get(
    "", response_model=list[DocumentOut], summary="Mes documents (les plus récents d'abord)"
)
def list_documents(
    db: DbSession,
    patient: PatientUser,
    category: DocumentCategory | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    consultation_id: int | None = None,
) -> list[MedicalDocument]:
    return document_service.list_documents(
        db, patient, category=category, q=q, consultation_id=consultation_id
    )


def upload_document(
    db: DbSession,
    patient: PatientUser,
    ip: ClientIP,
    file: Annotated[UploadFile, File(description="PDF, JPEG, PNG ou WEBP")],
    title: Annotated[Title, Form()],
    category: Annotated[DocumentCategory, Form()],
    document_date: Annotated[date | None, Form()] = None,
    notes: Annotated[str | None, Form(max_length=2000)] = None,
    consultation_id: Annotated[int | None, Form()] = None,
    manual_text: Annotated[str | None, Form(max_length=200_000)] = None,
) -> MedicalDocument:
    content = document_service.read_upload(file.file)
    form = UploadForm(
        title=title,
        category=category,
        document_date=document_date,
        notes=notes,
        consultation_id=consultation_id,
        manual_text=manual_text,
    )
    return document_service.create_document(
        db, patient, form, content=content, filename=file.filename, ip_address=ip
    )


router.add_api_route(
    "",
    upload_document,
    methods=["POST"],
    status_code=201,
    response_model=DocumentDetailOut,
    summary="Déposer un document (vérifié, chiffré, texte extrait)",
    route_class_override=_SizeCheckedUploadRoute,
    max_body_size=document_service.UPLOAD_BODY_CEILING_BYTES,
    form_limits={"max_files": 1, "max_fields": 10},
)


@router.get("/{document_id}", response_model=DocumentDetailOut, summary="Détail d'un document")
def get_document(document_id: int, db: DbSession, patient: PatientUser) -> MedicalDocument:
    return document_service.get_owned_document(db, patient, document_id)


@router.patch("/{document_id}", response_model=DocumentDetailOut, summary="Modifier un document")
def update_document(
    document_id: int, data: DocumentUpdate, db: DbSession, patient: PatientUser, ip: ClientIP
) -> MedicalDocument:
    return document_service.update_document(db, patient, document_id, data, ip_address=ip)


@router.delete("/{document_id}", status_code=204, summary="Supprimer un document et son fichier")
def delete_document(document_id: int, db: DbSession, patient: PatientUser, ip: ClientIP) -> None:
    document_service.delete_document(db, patient, document_id, ip_address=ip)


@router.get(
    "/{document_id}/file",
    response_class=Response,
    responses=_FILE_RESPONSES,
    summary="Télécharger le fichier original (déchiffré)",
)
def download_document_file(
    document_id: int,
    db: DbSession,
    patient: PatientUser,
    ip: ClientIP,
    disposition: Disposition = "inline",
) -> Response:
    document, content = document_service.download_document(
        db, patient, document_id, disposition=disposition, ip_address=ip
    )
    return document_service.file_response(document, content, disposition)


@router.post(
    "/{document_id}/extract-text",
    response_model=DocumentDetailOut,
    summary="Relancer l'extraction du texte (PDF / OCR)",
)
def extract_document_text(document_id: int, db: DbSession, patient: PatientUser) -> MedicalDocument:
    return document_service.reextract_text(db, patient, document_id)
