"""Enumerations shared by the ORM models, the Pydantic schemas and the frontend contract.

Member names equal their values; the database stores the values (VARCHAR + CHECK constraint).
"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    patient = "patient"
    doctor = "doctor"
    caregiver = "caregiver"
    admin = "admin"


class Language(StrEnum):
    fr = "fr"
    en = "en"
    ar = "ar"


class DoctorVerification(StrEnum):
    pending = "pending"
    verified = "verified"
    rejected = "rejected"


class CenterVerification(StrEnum):
    synthetic_demo = "synthetic_demo"
    unverified = "unverified"
    verified = "verified"
    rejected = "rejected"


class CenterType(StrEnum):
    public_hospital = "public_hospital"
    private_clinic = "private_clinic"
    primary_care_center = "primary_care_center"
    medical_office = "medical_office"
    laboratory = "laboratory"
    imaging_center = "imaging_center"


class ServiceType(StrEnum):
    consultation = "consultation"
    laboratory_test = "laboratory_test"
    imaging = "imaging"
    follow_up_program = "follow_up_program"
    other = "other"


class PreferenceCode(StrEnum):
    public_transport = "public_transport"
    wheelchair_access = "wheelchair_access"
    telemedicine = "telemedicine"
    cnam_convention = "cnam_convention"
    parking = "parking"
    language_ar = "language_ar"
    language_fr = "language_fr"
    language_en = "language_en"


class DocumentCategory(StrEnum):
    medical_report = "medical_report"
    lab_result = "lab_result"
    prescription = "prescription"
    exam_report = "exam_report"
    other = "other"


class TextSource(StrEnum):
    none = "none"
    manual = "manual"
    pdf_text = "pdf_text"
    ocr = "ocr"


class OcrStatus(StrEnum):
    not_needed = "not_needed"
    done = "done"
    unavailable = "unavailable"
    failed = "failed"
    no_text_found = "no_text_found"


class ConsultationStatus(StrEnum):
    planned = "planned"
    done = "done"
    cancelled = "cancelled"


class RecordSource(StrEnum):
    patient = "patient"
    clinician = "clinician"


class CarePlanStatus(StrEnum):
    active = "active"
    completed = "completed"
    cancelled = "cancelled"


class AppointmentStatus(StrEnum):
    planned = "planned"
    confirmed = "confirmed"
    done = "done"
    cancelled = "cancelled"
    missed = "missed"


class AppointmentKind(StrEnum):
    patient_recorded = "patient_recorded"
    simulated_demo = "simulated_demo"


class PreparationStatus(StrEnum):
    draft = "draft"
    ready = "ready"


class PrepOrigin(StrEnum):
    patient = "patient"
    document = "document"
    consultation = "consultation"
    ai = "ai"


class GrantStatus(StrEnum):
    active = "active"
    expired = "expired"
    revoked = "revoked"


class AIKind(StrEnum):
    navigator = "navigator"
    document_summary = "document_summary"
    consultation_prep = "consultation_prep"


class AIStatus(StrEnum):
    ok = "ok"
    invalid_output = "invalid_output"
    unavailable = "unavailable"
    timeout = "timeout"
    error = "error"


class AuditOutcome(StrEnum):
    success = "success"
    denied = "denied"
    error = "error"
