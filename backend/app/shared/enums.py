"""Canonical enumerations shared across all WaselCare modules.

Contract reference: docs/contracts/shared-schemas.md
"""

from enum import Enum


class ActorRole(str, Enum):
    PATIENT = "patient"
    CLINICIAN = "clinician"
    PHARMACIST = "pharmacist"
    CAREGIVER = "caregiver"
    CLINIC_STAFF = "clinic_staff"
    ADMIN = "admin"
    INSURER_REVIEWER = "insurer_reviewer"  # Reserved post-MVP


class OrganizationType(str, Enum):
    CLINIC = "clinic"
    HOSPITAL = "hospital"
    PHARMACY = "pharmacy"
    LABORATORY = "laboratory"
    INSURER = "insurer"  # Reserved post-MVP


class VerificationStatus(str, Enum):
    SELF_REPORTED = "self_reported"
    AI_EXTRACTED = "ai_extracted"
    PATIENT_CONFIRMED = "patient_confirmed"
    CLINICIAN_VERIFIED = "clinician_verified"
    REJECTED = "rejected"


class AIOutputStatus(str, Enum):
    DRAFT = "draft"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class ProvenanceSourceType(str, Enum):
    PATIENT_INPUT = "patient_input"
    CLINICIAN_ENTRY = "clinician_entry"
    PHARMACIST_ENTRY = "pharmacist_entry"
    DOCUMENT_EXTRACTION = "document_extraction"
    AI_GENERATED = "ai_generated"
    EXTERNAL_IMPORT = "external_import"


class DataCategory(str, Enum):
    PROFILE = "profile"
    ALLERGIES = "allergies"
    GENERAL_CONDITIONS = "general_conditions"
    OBSERVATIONS = "observations"
    DOCUMENTS = "documents"
    MEDICATIONS = "medications"
    PRESCRIPTIONS = "prescriptions"
    ENCOUNTERS = "encounters"
    CARE_TASKS = "care_tasks"
    APPOINTMENTS = "appointments"
    CANCER = "cancer"
    DIABETES = "diabetes"


class GrantType(str, Enum):
    CAREGIVER_DELEGATION = "caregiver_delegation"
    CLINICIAN_SHARE = "clinician_share"
    ORGANIZATION_SHARE = "organization_share"
    CLAIM_EVIDENCE = "claim_evidence"  # Reserved post-MVP


class GrantStatus(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


class AccessPurpose(str, Enum):
    SELF_MANAGEMENT = "self_management"
    TREATMENT = "treatment"
    DISPENSING = "dispensing"
    CAREGIVER_SUPPORT = "caregiver_support"
    CARE_COORDINATION = "care_coordination"
    AUDIT_REVIEW = "audit_review"


class ConsentDecision(str, Enum):
    GRANTED = "granted"
    MODIFIED = "modified"
    REVOKED = "revoked"


class AuditOutcome(str, Enum):
    ALLOWED = "allowed"
    DENIED = "denied"


class ConditionModuleType(str, Enum):
    CANCER = "cancer"
    DIABETES = "diabetes"


class ConditionCaseStatus(str, Enum):
    ACTIVE = "active"
    REMISSION = "remission"
    INACTIVE = "inactive"
    CLOSED = "closed"


class DocumentType(str, Enum):
    DISCHARGE_SUMMARY = "discharge_summary"
    LAB_REPORT = "lab_report"
    IMAGING_REPORT = "imaging_report"
    PRESCRIPTION = "prescription"
    REFERRAL_LETTER = "referral_letter"
    PATHOLOGY_REPORT = "pathology_report"
    OTHER = "other"


class ProcessingJobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_MANUAL_REVIEW = "needs_manual_review"


class PrescriptionStatus(str, Enum):
    DRAFT = "draft"
    SIGNED = "signed"
    PARTIALLY_DISPENSED = "partially_dispensed"
    DISPENSED = "dispensed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class CareTaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    STATUS_UNKNOWN = "status_unknown"
    CANCELLED = "cancelled"
