"""Diabetes-module-local enumerations (docs/contracts/data-dictionary.md section 6)."""

from enum import Enum


class DiabetesType(str, Enum):
    TYPE_1 = "type_1"
    TYPE_2 = "type_2"
    GESTATIONAL = "gestational"
    OTHER = "other"


class GlucoseUnit(str, Enum):
    MG_DL = "mg/dL"
    MMOL_L = "mmol/L"


class GlucoseContext(str, Enum):
    FASTING = "fasting"
    PRE_MEAL = "pre_meal"
    POST_MEAL = "post_meal"
    BEDTIME = "bedtime"
    RANDOM = "random"


class DiabetesRecordType(str, Enum):
    """`record_type` values emitted in `ConditionMeasurementRecorded` payloads."""

    GLUCOSE_READING = "glucose_reading"
    HBA1C_RECORD = "hba1c_record"
    SYMPTOM_REPORT = "diabetes_symptom_report"
    FOLLOW_UP = "diabetes_follow_up"
