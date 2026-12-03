"""Unit tests for Diabetes domain rules: unit conversion, bounds, trends, and no-dosing safety."""

from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.modules.diabetes.enums import DiabetesType, GlucoseContext, GlucoseUnit
from app.modules.diabetes.models import DiabetesCase, DiabetesMonitoringPlan, GlucoseReading
from app.modules.diabetes.schemas import (
    DiabetesProfileUpdate,
    GlucoseReadingCreate,
    HbA1cRecordCreate,
)
from app.modules.diabetes.service import (
    compute_trends_from_readings,
    convert_mg_dl_to_mmol_l,
    convert_to_mg_dl,
)
from app.shared.enums import ActorRole, VerificationStatus
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.ids import new_uuid
from app.shared.time import utc_now


def _make_reading(value_mg_dl: float, *, days_ago: float = 0.0) -> GlucoseReading:
    ts = utc_now() - timedelta(days=days_ago)
    return GlucoseReading(
        id=new_uuid(),
        condition_case_id=new_uuid(),
        patient_id=new_uuid(),
        value_mg_dl=value_mg_dl,
        original_value=value_mg_dl,
        original_unit=GlucoseUnit.MG_DL.value,
        measured_at=ts,
        context=GlucoseContext.FASTING.value,
        source_device="Synthetic Meter",
        verification_status=VerificationStatus.SELF_REPORTED.value,
        recorded_by_user_id=new_uuid(),
        recorded_by_role=ActorRole.PATIENT.value,
        created_at=ts,
    )


def test_mmol_to_mg_dl_and_reverse_conversion_accuracy() -> None:
    assert convert_to_mg_dl(100.0, GlucoseUnit.MG_DL) == 100.0
    assert convert_to_mg_dl(5.55, GlucoseUnit.MMOL_L) == pytest.approx(100.0, abs=0.05)
    assert convert_to_mg_dl(7.0, GlucoseUnit.MMOL_L) == pytest.approx(126.13, abs=0.02)
    assert convert_mg_dl_to_mmol_l(180.18) == pytest.approx(10.0, abs=0.01)


@pytest.mark.parametrize("bad_value", [0.0, -1.0, -55.4])
def test_physiological_bounds_reject_non_positive_values(bad_value: float) -> None:
    with pytest.raises(WaselCareError) as exc_info:
        convert_to_mg_dl(bad_value, GlucoseUnit.MG_DL)
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(ValidationError):
        GlucoseReadingCreate(
            value=bad_value, unit=GlucoseUnit.MMOL_L, context=GlucoseContext.FASTING
        )


def test_excessive_upper_bound_rejected() -> None:
    with pytest.raises(ValidationError):
        GlucoseReadingCreate(value=2500.0, unit=GlucoseUnit.MG_DL, context=GlucoseContext.RANDOM)
    with pytest.raises(ValidationError):
        GlucoseReadingCreate(value=150.0, unit=GlucoseUnit.MMOL_L, context=GlucoseContext.RANDOM)
    with pytest.raises(ValidationError):
        HbA1cRecordCreate(value_percent=0.0, test_date=utc_now().date())
    with pytest.raises(ValidationError):
        HbA1cRecordCreate(value_percent=35.0, test_date=utc_now().date())


def test_target_range_validation_requires_max_gt_min() -> None:
    with pytest.raises(ValidationError):
        DiabetesProfileUpdate(
            diabetes_type=DiabetesType.TYPE_2,
            target_fasting_min=130.0,
            target_fasting_max=110.0,
        )


def test_trends_on_empty_readings() -> None:
    case_id = new_uuid()
    stats = compute_trends_from_readings(
        condition_case_id=case_id,
        readings=[],
        window_days=14,
        target_min_mg_dl=80.0,
        target_max_mg_dl=130.0,
    )
    assert stats.reading_count == 0
    assert stats.min_mg_dl is None
    assert stats.max_mg_dl is None
    assert stats.avg_mg_dl is None
    assert stats.in_range_count == 0
    assert stats.below_range_count == 0
    assert stats.above_range_count == 0
    assert stats.latest_reading is None


def test_trends_on_single_reading() -> None:
    case_id = new_uuid()
    reading = _make_reading(112.0, days_ago=1.0)
    stats = compute_trends_from_readings(
        condition_case_id=case_id,
        readings=[reading],
        window_days=14,
        target_min_mg_dl=80.0,
        target_max_mg_dl=130.0,
    )
    assert stats.reading_count == 1
    assert stats.min_mg_dl == 112.0
    assert stats.max_mg_dl == 112.0
    assert stats.avg_mg_dl == 112.0
    assert stats.in_range_count == 1
    assert stats.below_range_count == 0
    assert stats.above_range_count == 0
    assert stats.latest_reading is not None
    assert stats.latest_reading.id == reading.id


def test_trends_on_multiple_readings_respects_window_and_ranges() -> None:
    case_id = new_uuid()
    now = utc_now()
    readings = [
        _make_reading(68.0, days_ago=0.5),   # below 80
        _make_reading(105.0, days_ago=2.0),  # in range
        _make_reading(125.0, days_ago=5.0),  # in range
        _make_reading(162.0, days_ago=9.0),  # above 130
        _make_reading(240.0, days_ago=20.0),  # outside 14-day window, inside 30-day window
    ]

    stats_14 = compute_trends_from_readings(
        condition_case_id=case_id,
        readings=readings,
        window_days=14,
        as_of=now,
        target_min_mg_dl=80.0,
        target_max_mg_dl=130.0,
    )
    assert stats_14.reading_count == 4
    assert stats_14.min_mg_dl == 68.0
    assert stats_14.max_mg_dl == 162.0
    assert stats_14.avg_mg_dl == 115.0
    assert stats_14.below_range_count == 1
    assert stats_14.in_range_count == 2
    assert stats_14.above_range_count == 1
    assert stats_14.latest_reading is not None
    assert stats_14.latest_reading.value_mg_dl == 68.0

    stats_7 = compute_trends_from_readings(
        condition_case_id=case_id,
        readings=readings,
        window_days=7,
        as_of=now,
        target_min_mg_dl=80.0,
        target_max_mg_dl=130.0,
    )
    assert stats_7.reading_count == 3

    stats_30 = compute_trends_from_readings(
        condition_case_id=case_id,
        readings=readings,
        window_days=30,
        as_of=now,
        target_min_mg_dl=80.0,
        target_max_mg_dl=130.0,
    )
    assert stats_30.reading_count == 5


def test_no_automated_insulin_or_dose_adjustment_fields() -> None:
    forbidden = ("insulin", "dose", "dosage", "bolus", "basal", "adjustment")
    for model in (DiabetesCase, DiabetesMonitoringPlan, GlucoseReading):
        cols = {col.lower() for col in model.__table__.columns.keys()}
        assert not any(term in col for col in cols for term in forbidden)

    with pytest.raises(ValidationError):
        GlucoseReadingCreate(
            value=110.0,
            unit=GlucoseUnit.MG_DL,
            context=GlucoseContext.FASTING,
            insulin_dose=4,  # type: ignore[call-arg]
        )
