"""Diabetes module application service (Member 7).

Request pipeline for every actor-facing method:
1. Resolve registry `ConditionCase` via `ConditionRegistryPort` (404 unless diabetes case).
2. Enforce module authorship role gate (e.g. clinician-only target/plan/follow-up writes) ->
   403 `ACCESS_DENIED_ROLE` with a `denied` AuditEvent BEFORE `PolicyEngine` runs.
3. Enforce `PolicyEngine.authorize(..., categories={DataCategory.DIABETES})` for relationship,
   scope, and active consent + audit logging.
4. Perform deterministic domain validation, commit, and publish `ConditionMeasurementRecorded`
   carrying identifiers and classification metadata only (zero PHI in event payloads).

Clinical safety: this service NEVER computes, recommends, or adjusts insulin or medication doses.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.diabetes.enums import (
    DiabetesRecordType,
    DiabetesType,
    GlucoseContext,
    GlucoseUnit,
)
from app.modules.diabetes.models import (
    DiabetesCase,
    DiabetesFollowUp,
    DiabetesMonitoringPlan,
    DiabetesSymptomReport,
    GlucoseReading,
    HbA1cRecord,
)
from app.modules.diabetes.ports import ConditionCaseRef, ConditionRegistryPort, PatientCorePort
from app.modules.diabetes.schemas import (
    ALLOWED_TREND_WINDOWS,
    MAX_GLUCOSE_MG_DL,
    MG_DL_PER_MMOL_L,
    DiabetesFollowUpCreate,
    DiabetesFollowUpDTO,
    DiabetesMonitoringPlanDTO,
    DiabetesProfileDTO,
    DiabetesProfileUpdate,
    DiabetesSummaryDTO,
    DiabetesSymptomReportCreate,
    DiabetesSymptomReportDTO,
    GlucoseReadingCreate,
    GlucoseReadingDTO,
    GlucoseReadingListResponse,
    GlucoseTrendStatsDTO,
    HbA1cRecordCreate,
    HbA1cRecordDTO,
)
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import (
    ActorRole,
    AuditOutcome,
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    VerificationStatus,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext, BaseDTO, PaginatedResponse
from app.shared.time import ensure_utc, utc_now

EVENT_CONDITION_MEASUREMENT_RECORDED = "ConditionMeasurementRecorded"
PRODUCER_MODULE = "diabetes"
RECENT_SYMPTOMS_IN_SUMMARY = 5


class DiabetesAction:
    """Action strings passed to `PolicyEngine.authorize` and recorded in AuditEvents.

    Caregivers can only hold `VIEW`, `RECORD_GLUCOSE`, or `RECORD_SYMPTOM` in `permitted_actions`
    alongside `DataCategory.DIABETES` in `data_categories`.
    """

    VIEW = "view_diabetes"
    RECORD_GLUCOSE = "record_glucose"
    RECORD_SYMPTOM = "record_symptom"
    HBA1C_CREATE = "diabetes.hba1c.create"
    PROFILE_UPDATE = "diabetes.profile.update"
    FOLLOW_UP_CREATE = "diabetes.follow_up.create"


class DiabetesResource:
    PROFILE = "diabetes_profile"
    GLUCOSE_READING = "glucose_reading"
    HBA1C_RECORD = "hba1c_record"
    SYMPTOM_REPORT = "diabetes_symptom_report"
    FOLLOW_UP = "diabetes_follow_up"


CLINICIAN_ONLY: frozenset[ActorRole] = frozenset({ActorRole.CLINICIAN})
MEASUREMENT_REPORTERS: frozenset[ActorRole] = frozenset(
    {ActorRole.PATIENT, ActorRole.CLINICIAN, ActorRole.CAREGIVER}
)
HBA1C_REPORTERS: frozenset[ActorRole] = frozenset({ActorRole.PATIENT, ActorRole.CLINICIAN})

DTO = TypeVar("DTO", bound=BaseDTO)


def convert_to_mg_dl(value: float, unit: GlucoseUnit) -> float:
    """Convert a positive glucose measurement to `mg/dL` (`1 mmol/L = 18.0182 mg/dL`)."""
    if value <= 0:
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.VALIDATION_ERROR,
            message="Glucose value must be greater than zero.",
            details={"value": value, "unit": unit.value},
        )
    mg_dl = value if unit == GlucoseUnit.MG_DL else value * MG_DL_PER_MMOL_L
    normalized = round(mg_dl, 2)
    if normalized > MAX_GLUCOSE_MG_DL:
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.VALIDATION_ERROR,
            message=f"Glucose value exceeds upper physiological bound ({MAX_GLUCOSE_MG_DL} mg/dL).",
            details={"value_mg_dl": normalized},
        )
    return normalized


def convert_mg_dl_to_mmol_l(value_mg_dl: float) -> float:
    """Convert a positive `mg/dL` reading into `mmol/L` rounded to 2 decimal places."""
    if value_mg_dl <= 0:
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.VALIDATION_ERROR,
            message="Glucose value must be greater than zero.",
            details={"value_mg_dl": value_mg_dl},
        )
    return round(value_mg_dl / MG_DL_PER_MMOL_L, 2)


def _not_found(message: str) -> WaselCareError:
    return WaselCareError(status_code=404, code=ErrorCode.RESOURCE_NOT_FOUND, message=message)


def _reading_to_dto(row: GlucoseReading) -> GlucoseReadingDTO:
    return GlucoseReadingDTO(
        id=row.id,
        condition_case_id=row.condition_case_id,
        patient_id=row.patient_id,
        value_mg_dl=row.value_mg_dl,
        value_mmol_l=convert_mg_dl_to_mmol_l(row.value_mg_dl),
        original_value=row.original_value,
        original_unit=GlucoseUnit(row.original_unit),
        measured_at=row.measured_at,
        context=GlucoseContext(row.context),
        source_device=row.source_device,
        verification_status=VerificationStatus(row.verification_status),
        recorded_by_user_id=row.recorded_by_user_id,
        recorded_by_role=ActorRole(row.recorded_by_role),
        created_at=row.created_at,
    )


def compute_trends_from_readings(
    *,
    condition_case_id: UUID,
    readings: Sequence[GlucoseReading],
    window_days: int = 14,
    as_of: datetime | None = None,
    target_min_mg_dl: float | None = None,
    target_max_mg_dl: float | None = None,
) -> GlucoseTrendStatsDTO:
    """Pure deterministic trend calculation over a 7, 14, or 30-day trailing window."""
    if window_days not in ALLOWED_TREND_WINDOWS:
        raise WaselCareError(
            status_code=400,
            code=ErrorCode.VALIDATION_ERROR,
            message=f"window_days must be one of {list(ALLOWED_TREND_WINDOWS)}.",
            details={"window_days": window_days},
        )

    effective_as_of = ensure_utc(as_of) if as_of is not None else utc_now()
    cutoff = effective_as_of - timedelta(days=window_days)

    in_window = [
        row
        for row in readings
        if cutoff <= ensure_utc(row.measured_at) <= effective_as_of
    ]
    in_window.sort(key=lambda r: ensure_utc(r.measured_at), reverse=True)

    if not in_window:
        return GlucoseTrendStatsDTO(
            condition_case_id=condition_case_id,
            window_days=window_days,
            as_of=effective_as_of,
            reading_count=0,
            target_min_mg_dl=target_min_mg_dl,
            target_max_mg_dl=target_max_mg_dl,
        )

    values = [float(r.value_mg_dl) for r in in_window]
    min_mg = round(min(values), 2)
    max_mg = round(max(values), 2)
    avg_mg = round(sum(values) / len(values), 2)

    in_range = 0
    below_range = 0
    above_range = 0
    if target_min_mg_dl is not None or target_max_mg_dl is not None:
        for val in values:
            if target_min_mg_dl is not None and val < target_min_mg_dl:
                below_range += 1
            elif target_max_mg_dl is not None and val > target_max_mg_dl:
                above_range += 1
            else:
                in_range += 1

    return GlucoseTrendStatsDTO(
        condition_case_id=condition_case_id,
        window_days=window_days,
        as_of=effective_as_of,
        reading_count=len(in_window),
        min_mg_dl=min_mg,
        max_mg_dl=max_mg,
        avg_mg_dl=avg_mg,
        min_mmol_l=convert_mg_dl_to_mmol_l(min_mg),
        max_mmol_l=convert_mg_dl_to_mmol_l(max_mg),
        avg_mmol_l=convert_mg_dl_to_mmol_l(avg_mg),
        target_min_mg_dl=target_min_mg_dl,
        target_max_mg_dl=target_max_mg_dl,
        in_range_count=in_range,
        below_range_count=below_range,
        above_range_count=above_range,
        latest_reading=_reading_to_dto(in_window[0]),
    )


class DiabetesService:
    """Implements `DiabetesServiceProtocol` and all REST operations for the diabetes module."""

    def __init__(
        self,
        db: Session,
        *,
        registry: ConditionRegistryPort,
        patient_core: PatientCorePort,
        policy: PolicyEngineProtocol,
        audit: AuditServiceProtocol,
        event_bus: EventBusProtocol,
    ) -> None:
        self._db = db
        self._registry = registry
        self._patient_core = patient_core
        self._policy = policy
        self._audit = audit
        self._event_bus = event_bus

    # ----------------------------------------------------------------------------------------
    # Access & boundary helpers
    # ----------------------------------------------------------------------------------------

    def _load_case(self, condition_case_id: UUID) -> ConditionCaseRef:
        case = self._registry.get_condition_case(condition_case_id)
        if case is None or case.module_type != ConditionModuleType.DIABETES:
            raise _not_found("Diabetes condition case not found.")
        return case

    def _authorize(
        self,
        actor: ActorContext,
        case: ConditionCaseRef,
        *,
        action: str,
        resource_type: str,
        resource_id: UUID | None = None,
        allowed_roles: frozenset[ActorRole] | None = None,
    ) -> None:
        rid = str(resource_id) if resource_id is not None else None
        if allowed_roles is not None and actor.active_role not in allowed_roles:
            self._audit.record_event(
                AuditEventCreate(
                    actor_user_id=actor.user_id,
                    actor_role=actor.active_role,
                    organization_id=actor.organization_id,
                    patient_id=case.patient_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=rid,
                    purpose=actor.purpose,
                    outcome=AuditOutcome.DENIED,
                    request_id=actor.request_id,
                    metadata_json={"reason": ErrorCode.ACCESS_DENIED_ROLE.value},
                )
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Your active role cannot perform this diabetes action.",
                details={
                    "active_role": actor.active_role.value,
                    "allowed_roles": sorted(role.value for role in allowed_roles),
                    "required_category": DataCategory.DIABETES.value,
                },
            )
        self._policy.authorize(
            actor,
            patient_id=case.patient_id,
            action=action,
            categories={DataCategory.DIABETES},
            resource_type=resource_type,
            resource_id=rid,
        )

    @staticmethod
    def _assert_case_open(case: ConditionCaseRef) -> None:
        if case.status == ConditionCaseStatus.CLOSED:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message="This diabetes case is closed; new diabetes records cannot be added.",
                details={"case_status": case.status.value},
            )

    def _paginate(
        self,
        stmt: Select[Any],
        count_stmt: Select[Any],
        dto: type[DTO],
        *,
        limit: int,
        offset: int,
    ) -> PaginatedResponse[DTO]:
        total = int(self._db.execute(count_stmt).scalar_one())
        rows: Sequence[object] = self._db.execute(stmt.limit(limit).offset(offset)).scalars().all()
        return PaginatedResponse[dto](  # type: ignore[valid-type]
            items=[dto.model_validate(row) for row in rows],
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(rows) < total,
        )

    def _publish_measurement(
        self,
        actor: ActorContext,
        case: ConditionCaseRef,
        *,
        record_type: DiabetesRecordType,
        record_id: UUID,
        effective_at: datetime,
        verification_status: VerificationStatus,
    ) -> None:
        """Emit `ConditionMeasurementRecorded` carrying identifiers only (event-contracts.md)."""
        self._event_bus.publish(
            DomainEvent(
                event_name=EVENT_CONDITION_MEASUREMENT_RECORDED,
                producer_module=PRODUCER_MODULE,
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=case.patient_id,
                correlation_id=actor.request_id,
                payload={
                    "condition_case_id": str(case.id),
                    "module_type": ConditionModuleType.DIABETES.value,
                    "data_category": DataCategory.DIABETES.value,
                    "record_type": record_type.value,
                    "record_id": str(record_id),
                    "effective_at": ensure_utc(effective_at).isoformat(),
                    "verification_status": verification_status.value,
                },
            )
        )

    def _build_profile_dto(self, case_row: DiabetesCase) -> DiabetesProfileDTO:
        plan_row = self._db.execute(
            select(DiabetesMonitoringPlan).where(
                DiabetesMonitoringPlan.condition_case_id == case_row.condition_case_id
            )
        ).scalar_one_or_none()
        return DiabetesProfileDTO(
            condition_case_id=case_row.condition_case_id,
            patient_id=case_row.patient_id,
            diabetes_type=DiabetesType(case_row.diabetes_type),
            diagnosis_date=case_row.diagnosis_date,
            target_fasting_min=case_row.target_fasting_min,
            target_fasting_max=case_row.target_fasting_max,
            verification_status=VerificationStatus(case_row.verification_status),
            recorded_by_user_id=case_row.recorded_by_user_id,
            recorded_by_role=ActorRole(case_row.recorded_by_role),
            monitoring_plan=(
                DiabetesMonitoringPlanDTO.model_validate(plan_row)
                if plan_row is not None
                else None
            ),
            created_at=case_row.created_at,
            updated_at=case_row.updated_at,
        )

    # ----------------------------------------------------------------------------------------
    # Diabetes profile & monitoring plan
    # ----------------------------------------------------------------------------------------

    def get_profile(self, condition_case_id: UUID, *, actor: ActorContext) -> DiabetesProfileDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.VIEW,
            resource_type=DiabetesResource.PROFILE,
            resource_id=case.id,
        )
        profile = self._db.get(DiabetesCase, case.id)
        if profile is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Diabetes profile has not been recorded by a clinician yet.",
                details={"reason": "profile_not_recorded"},
            )
        return self._build_profile_dto(profile)

    def upsert_profile(
        self,
        condition_case_id: UUID,
        payload: DiabetesProfileUpdate,
        *,
        actor: ActorContext,
    ) -> DiabetesProfileDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.PROFILE_UPDATE,
            resource_type=DiabetesResource.PROFILE,
            resource_id=case.id,
            allowed_roles=CLINICIAN_ONLY,
        )
        self._assert_case_open(case)
        if not self._patient_core.patient_exists(case.patient_id):
            raise _not_found("Patient record does not exist.")

        profile = self._db.get(DiabetesCase, case.id)
        if profile is None:
            if payload.diabetes_type is None:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="diabetes_type is required when creating a diabetes profile.",
                )
            profile = DiabetesCase(
                condition_case_id=case.id,
                patient_id=case.patient_id,
                diabetes_type=payload.diabetes_type.value,
                diagnosis_date=payload.diagnosis_date,
                target_fasting_min=payload.target_fasting_min,
                target_fasting_max=payload.target_fasting_max,
                verification_status=VerificationStatus.CLINICIAN_VERIFIED.value,
                recorded_by_user_id=actor.user_id,
                recorded_by_role=actor.active_role.value,
            )
            self._db.add(profile)
        else:
            next_min = (
                payload.target_fasting_min
                if payload.target_fasting_min is not None
                else profile.target_fasting_min
            )
            next_max = (
                payload.target_fasting_max
                if payload.target_fasting_max is not None
                else profile.target_fasting_max
            )
            if next_min is not None and next_max is not None and next_max <= next_min:
                raise WaselCareError(
                    status_code=400,
                    code=ErrorCode.VALIDATION_ERROR,
                    message="target_fasting_max must be greater than target_fasting_min.",
                )
            if payload.diabetes_type is not None:
                profile.diabetes_type = payload.diabetes_type.value
            if payload.diagnosis_date is not None:
                profile.diagnosis_date = payload.diagnosis_date
            if payload.target_fasting_min is not None:
                profile.target_fasting_min = payload.target_fasting_min
            if payload.target_fasting_max is not None:
                profile.target_fasting_max = payload.target_fasting_max
            profile.recorded_by_user_id = actor.user_id
            profile.recorded_by_role = actor.active_role.value
            profile.verification_status = VerificationStatus.CLINICIAN_VERIFIED.value

        if payload.frequency_instructions is not None:
            plan = self._db.execute(
                select(DiabetesMonitoringPlan).where(
                    DiabetesMonitoringPlan.condition_case_id == case.id
                )
            ).scalar_one_or_none()
            if plan is None:
                plan = DiabetesMonitoringPlan(
                    condition_case_id=case.id,
                    frequency_instructions=payload.frequency_instructions,
                    defined_by_clinician_id=actor.user_id,
                )
                self._db.add(plan)
            else:
                plan.frequency_instructions = payload.frequency_instructions
                plan.defined_by_clinician_id = actor.user_id

        self._db.commit()
        self._db.refresh(profile)
        return self._build_profile_dto(profile)

    # ----------------------------------------------------------------------------------------
    # Glucose readings & trends
    # ----------------------------------------------------------------------------------------

    def list_glucose_readings(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        window_days: int = 14,
        limit: int = 20,
        offset: int = 0,
    ) -> GlucoseReadingListResponse:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.VIEW,
            resource_type=DiabetesResource.GLUCOSE_READING,
        )
        trends = self.compute_glucose_trends(case.id, days=window_days)

        where = GlucoseReading.condition_case_id == case.id
        total = int(
            self._db.execute(
                select(func.count()).select_from(GlucoseReading).where(where)
            ).scalar_one()
        )
        rows = (
            self._db.execute(
                select(GlucoseReading)
                .where(where)
                .order_by(GlucoseReading.measured_at.desc(), GlucoseReading.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            .scalars()
            .all()
        )
        return GlucoseReadingListResponse(
            items=[_reading_to_dto(row) for row in rows],
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(rows) < total,
            trends=trends,
        )

    def create_glucose_reading(
        self,
        condition_case_id: UUID,
        payload: GlucoseReadingCreate,
        *,
        actor: ActorContext,
    ) -> GlucoseReadingDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.RECORD_GLUCOSE,
            resource_type=DiabetesResource.GLUCOSE_READING,
            allowed_roles=MEASUREMENT_REPORTERS,
        )
        self._assert_case_open(case)
        if not self._patient_core.patient_exists(case.patient_id):
            raise _not_found("Patient record does not exist.")

        value_mg_dl = convert_to_mg_dl(payload.value, payload.unit)
        measured_at = payload.measured_at or utc_now()
        verification = (
            VerificationStatus.CLINICIAN_VERIFIED
            if actor.active_role == ActorRole.CLINICIAN
            else VerificationStatus.SELF_REPORTED
        )

        reading = GlucoseReading(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            value_mg_dl=value_mg_dl,
            original_value=payload.value,
            original_unit=payload.unit.value,
            measured_at=measured_at,
            context=payload.context.value,
            source_device=payload.source_device,
            verification_status=verification.value,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
        )
        self._db.add(reading)
        self._db.commit()
        self._db.refresh(reading)
        self._publish_measurement(
            actor,
            case,
            record_type=DiabetesRecordType.GLUCOSE_READING,
            record_id=reading.id,
            effective_at=reading.measured_at,
            verification_status=verification,
        )
        return _reading_to_dto(reading)

    # ----------------------------------------------------------------------------------------
    # HbA1c records
    # ----------------------------------------------------------------------------------------

    def list_hba1c_records(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[HbA1cRecordDTO]:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.VIEW,
            resource_type=DiabetesResource.HBA1C_RECORD,
        )
        where = HbA1cRecord.condition_case_id == case.id
        stmt = (
            select(HbA1cRecord)
            .where(where)
            .order_by(HbA1cRecord.test_date.desc(), HbA1cRecord.created_at.desc())
        )
        count = select(func.count()).select_from(HbA1cRecord).where(where)
        return self._paginate(stmt, count, HbA1cRecordDTO, limit=limit, offset=offset)

    def create_hba1c_record(
        self,
        condition_case_id: UUID,
        payload: HbA1cRecordCreate,
        *,
        actor: ActorContext,
    ) -> HbA1cRecordDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.HBA1C_CREATE,
            resource_type=DiabetesResource.HBA1C_RECORD,
            allowed_roles=HBA1C_REPORTERS,
        )
        self._assert_case_open(case)
        if not self._patient_core.patient_exists(case.patient_id):
            raise _not_found("Patient record does not exist.")

        verification = (
            VerificationStatus.CLINICIAN_VERIFIED
            if actor.active_role == ActorRole.CLINICIAN
            else VerificationStatus.SELF_REPORTED
        )
        record = HbA1cRecord(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            value_percent=round(payload.value_percent, 2),
            test_date=payload.test_date,
            source_document_id=payload.source_document_id,
            observation_id=payload.observation_id,
            verification_status=verification.value,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
        )
        self._db.add(record)
        self._db.commit()
        self._db.refresh(record)
        self._publish_measurement(
            actor,
            case,
            record_type=DiabetesRecordType.HBA1C_RECORD,
            record_id=record.id,
            effective_at=record.created_at,
            verification_status=verification,
        )
        return HbA1cRecordDTO.model_validate(record)

    # ----------------------------------------------------------------------------------------
    # Symptom reports
    # ----------------------------------------------------------------------------------------

    def list_symptoms(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[DiabetesSymptomReportDTO]:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.VIEW,
            resource_type=DiabetesResource.SYMPTOM_REPORT,
        )
        where = DiabetesSymptomReport.condition_case_id == case.id
        stmt = (
            select(DiabetesSymptomReport)
            .where(where)
            .order_by(DiabetesSymptomReport.created_at.desc())
        )
        count = select(func.count()).select_from(DiabetesSymptomReport).where(where)
        return self._paginate(stmt, count, DiabetesSymptomReportDTO, limit=limit, offset=offset)

    def create_symptom(
        self,
        condition_case_id: UUID,
        payload: DiabetesSymptomReportCreate,
        *,
        actor: ActorContext,
    ) -> DiabetesSymptomReportDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.RECORD_SYMPTOM,
            resource_type=DiabetesResource.SYMPTOM_REPORT,
            allowed_roles=MEASUREMENT_REPORTERS,
        )
        self._assert_case_open(case)
        verification = (
            VerificationStatus.CLINICIAN_VERIFIED
            if actor.active_role == ActorRole.CLINICIAN
            else VerificationStatus.SELF_REPORTED
        )
        report = DiabetesSymptomReport(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            symptom_name=payload.symptom_name,
            severity_grade=payload.severity_grade,
            onset_at=payload.onset_at,
            patient_note=payload.patient_note,
            verification_status=verification.value,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
        )
        self._db.add(report)
        self._db.commit()
        self._db.refresh(report)
        self._publish_measurement(
            actor,
            case,
            record_type=DiabetesRecordType.SYMPTOM_REPORT,
            record_id=report.id,
            effective_at=report.onset_at or report.created_at,
            verification_status=verification,
        )
        return DiabetesSymptomReportDTO.model_validate(report)

    # ----------------------------------------------------------------------------------------
    # Follow-ups
    # ----------------------------------------------------------------------------------------

    def list_follow_ups(
        self,
        condition_case_id: UUID,
        *,
        actor: ActorContext,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[DiabetesFollowUpDTO]:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.VIEW,
            resource_type=DiabetesResource.FOLLOW_UP,
        )
        where = DiabetesFollowUp.condition_case_id == case.id
        stmt = (
            select(DiabetesFollowUp)
            .where(where)
            .order_by(DiabetesFollowUp.due_date.asc())
        )
        count = select(func.count()).select_from(DiabetesFollowUp).where(where)
        return self._paginate(stmt, count, DiabetesFollowUpDTO, limit=limit, offset=offset)

    def create_follow_up(
        self,
        condition_case_id: UUID,
        payload: DiabetesFollowUpCreate,
        *,
        actor: ActorContext,
    ) -> DiabetesFollowUpDTO:
        case = self._load_case(condition_case_id)
        self._authorize(
            actor,
            case,
            action=DiabetesAction.FOLLOW_UP_CREATE,
            resource_type=DiabetesResource.FOLLOW_UP,
            allowed_roles=CLINICIAN_ONLY,
        )
        self._assert_case_open(case)
        follow_up = DiabetesFollowUp(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            due_date=payload.due_date,
            outstanding_test=payload.outstanding_test,
            pending_result=payload.pending_result,
            assigned_clinician_id=payload.assigned_clinician_id or actor.user_id,
            care_task_id=payload.care_task_id,
        )
        self._db.add(follow_up)
        self._db.commit()
        self._db.refresh(follow_up)
        self._publish_measurement(
            actor,
            case,
            record_type=DiabetesRecordType.FOLLOW_UP,
            record_id=follow_up.id,
            effective_at=follow_up.created_at,
            verification_status=VerificationStatus.CLINICIAN_VERIFIED,
        )
        return DiabetesFollowUpDTO.model_validate(follow_up)

    # ----------------------------------------------------------------------------------------
    # DiabetesServiceProtocol (interfaces.py) — callers authorize DataCategory.DIABETES first
    # ----------------------------------------------------------------------------------------

    def compute_glucose_trends(
        self,
        condition_case_id: UUID,
        days: int = 14,
        *,
        as_of: datetime | None = None,
    ) -> GlucoseTrendStatsDTO:
        case = self._load_case(condition_case_id)
        profile = self._db.get(DiabetesCase, case.id)
        readings = (
            self._db.execute(
                select(GlucoseReading).where(GlucoseReading.condition_case_id == case.id)
            )
            .scalars()
            .all()
        )
        return compute_trends_from_readings(
            condition_case_id=case.id,
            readings=readings,
            window_days=days,
            as_of=as_of,
            target_min_mg_dl=profile.target_fasting_min if profile else None,
            target_max_mg_dl=profile.target_fasting_max if profile else None,
        )

    def get_case_summary(self, condition_case_id: UUID) -> DiabetesSummaryDTO:
        case = self._load_case(condition_case_id)
        profile_row = self._db.get(DiabetesCase, case.id)
        profile_dto = self._build_profile_dto(profile_row) if profile_row is not None else None
        trends_14d = self.compute_glucose_trends(case.id, days=14)
        latest_hba1c_row = (
            self._db.execute(
                select(HbA1cRecord)
                .where(HbA1cRecord.condition_case_id == case.id)
                .order_by(HbA1cRecord.test_date.desc(), HbA1cRecord.created_at.desc())
                .limit(1)
            )
            .scalars()
            .first()
        )
        pending_follow_ups = int(
            self._db.execute(
                select(func.count())
                .select_from(DiabetesFollowUp)
                .where(
                    DiabetesFollowUp.condition_case_id == case.id,
                    DiabetesFollowUp.pending_result.is_(True),
                )
            ).scalar_one()
        )
        recent_symptoms = (
            self._db.execute(
                select(DiabetesSymptomReport)
                .where(DiabetesSymptomReport.condition_case_id == case.id)
                .order_by(DiabetesSymptomReport.created_at.desc())
                .limit(RECENT_SYMPTOMS_IN_SUMMARY)
            )
            .scalars()
            .all()
        )
        return DiabetesSummaryDTO(
            condition_case_id=case.id,
            patient_id=case.patient_id,
            case_status=case.status,
            profile_status="recorded" if profile_dto is not None else "pending",
            profile=profile_dto,
            trends_14d=trends_14d,
            latest_hba1c=(
                HbA1cRecordDTO.model_validate(latest_hba1c_row)
                if latest_hba1c_row is not None
                else None
            ),
            pending_follow_ups=pending_follow_ups,
            recent_symptom_reports=[
                DiabetesSymptomReportDTO.model_validate(row) for row in recent_symptoms
            ],
            generated_at=utc_now(),
        )
