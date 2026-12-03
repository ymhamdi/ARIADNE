"""Create medication, cancer, and diabetes schema tables.

Revision ID: 0005_med_cancer_diabetes
Revises: 0004_documents
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_med_cancer_diabetes"
down_revision: str | Sequence[str] | None = "0004_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # medication schema
    # ------------------------------------------------------------------
    op.create_table(
        "prescriptions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("prescriber_user_id", sa.Uuid(), nullable=False),
        sa.Column("prescriber_name", sa.String(120), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("organization_name", sa.String(160), nullable=True),
        sa.Column("encounter_id", sa.Uuid(), nullable=True),
        sa.Column("verification_code_hash", sa.String(128), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="signed"),
        sa.Column("signature_ref", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="medication",
    )
    op.create_index(
        "ix_prescriptions_patient_id",
        "prescriptions",
        ["patient_id"],
        schema="medication",
    )
    op.create_index(
        "ix_prescriptions_verification_code_hash",
        "prescriptions",
        ["verification_code_hash"],
        schema="medication",
    )

    op.create_table(
        "prescription_lines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "prescription_id",
            sa.Uuid(),
            sa.ForeignKey("medication.prescriptions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("drug_name", sa.String(200), nullable=False),
        sa.Column("drug_code", sa.String(64), nullable=True),
        sa.Column("dose_text", sa.String(120), nullable=False),
        sa.Column("route", sa.String(64), nullable=True),
        sa.Column("frequency", sa.String(120), nullable=True),
        sa.Column("prescribed_quantity", sa.Integer(), nullable=False),
        sa.Column("dispensed_quantity_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_text", sa.String(120), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        schema="medication",
    )
    op.create_index(
        "ix_prescription_lines_prescription_id",
        "prescription_lines",
        ["prescription_id"],
        schema="medication",
    )

    op.create_table(
        "medication_statements",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("drug_name", sa.String(200), nullable=False),
        sa.Column("drug_code", sa.String(64), nullable=True),
        sa.Column("dose_text", sa.String(120), nullable=False),
        sa.Column("route", sa.String(64), nullable=True),
        sa.Column("frequency", sa.String(120), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column(
            "prescription_line_id",
            sa.Uuid(),
            sa.ForeignKey("medication.prescription_lines.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("source_reference_json", sa.JSON(), nullable=True),
        sa.Column(
            "verification_status",
            sa.String(32),
            nullable=False,
            server_default="self_reported",
        ),
        sa.Column("data_category", sa.String(32), nullable=False, server_default="medications"),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="medication",
    )
    op.create_index(
        "ix_medication_statements_patient_id",
        "medication_statements",
        ["patient_id"],
        schema="medication",
    )
    op.create_index(
        "ix_medication_statements_prescription_line_id",
        "medication_statements",
        ["prescription_line_id"],
        schema="medication",
    )

    op.create_table(
        "medication_case_links",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "medication_id",
            sa.Uuid(),
            sa.ForeignKey("medication.medication_statements.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("indication_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("medication_id", "condition_case_id", name="uq_med_case_link"),
        schema="medication",
    )
    op.create_index(
        "ix_medication_case_links_medication_id",
        "medication_case_links",
        ["medication_id"],
        schema="medication",
    )
    op.create_index(
        "ix_medication_case_links_condition_case_id",
        "medication_case_links",
        ["condition_case_id"],
        schema="medication",
    )

    op.create_table(
        "dispense_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "prescription_line_id",
            sa.Uuid(),
            sa.ForeignKey("medication.prescription_lines.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("pharmacy_org_id", sa.Uuid(), nullable=False),
        sa.Column("pharmacist_user_id", sa.Uuid(), nullable=False),
        sa.Column("dispensed_quantity", sa.Integer(), nullable=False),
        sa.Column("dispense_type", sa.String(32), nullable=False),
        sa.Column("dispensed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=True, unique=True),
        sa.Column("notes", sa.Text(), nullable=True),
        schema="medication",
    )
    op.create_index(
        "ix_dispense_events_prescription_line_id",
        "dispense_events",
        ["prescription_line_id"],
        schema="medication",
    )

    op.create_table(
        "medication_review_flags",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("prescription_ids", sa.JSON(), nullable=False),
        sa.Column("flag_type", sa.String(64), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("source_type", sa.String(32), nullable=False, server_default="system_rule"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        schema="medication",
    )
    op.create_index(
        "ix_medication_review_flags_patient_id",
        "medication_review_flags",
        ["patient_id"],
        schema="medication",
    )

    # ------------------------------------------------------------------
    # cancer schema
    # ------------------------------------------------------------------
    op.create_table(
        "cancer_cases",
        sa.Column("condition_case_id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("diagnosis_label", sa.String(200), nullable=False),
        sa.Column("diagnosis_date", sa.Date(), nullable=True),
        sa.Column("stage_summary", sa.String(500), nullable=True),
        sa.Column("oncology_team_summary", sa.String(500), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="cancer",
    )
    op.create_index("ix_cancer_cases_patient_id", "cancer_cases", ["patient_id"], schema="cancer")

    op.create_table(
        "treatment_plans",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("regimen_name", sa.String(200), nullable=False),
        sa.Column("protocol_ref", sa.String(200), nullable=True),
        sa.Column("planned_cycles", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("approved_by_clinician_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("planned_cycles >= 1", name="planned_cycles_positive"),
        schema="cancer",
    )
    op.create_index(
        "ix_treatment_plans_condition_case_id",
        "treatment_plans",
        ["condition_case_id"],
        schema="cancer",
    )
    op.create_index(
        "ix_treatment_plans_patient_id",
        "treatment_plans",
        ["patient_id"],
        schema="cancer",
    )

    op.create_table(
        "chemo_cycles",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "treatment_plan_id",
            sa.Uuid(),
            sa.ForeignKey("cancer.treatment_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cycle_number", sa.Integer(), nullable=False),
        sa.Column("planned_start_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("treatment_plan_id", "cycle_number", name="plan_cycle_number"),
        sa.CheckConstraint("cycle_number >= 1", name="cycle_number_positive"),
        schema="cancer",
    )
    op.create_index(
        "ix_chemo_cycles_treatment_plan_id",
        "chemo_cycles",
        ["treatment_plan_id"],
        schema="cancer",
    )

    op.create_table(
        "treatment_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "cycle_id",
            sa.Uuid(),
            sa.ForeignKey("cancer.chemo_cycles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("facility_org_id", sa.Uuid(), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("clinician_note_ref", sa.Uuid(), nullable=True),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="cancer",
    )
    op.create_index(
        "ix_treatment_sessions_cycle_id",
        "treatment_sessions",
        ["cycle_id"],
        schema="cancer",
    )
    op.create_index(
        "ix_treatment_sessions_condition_case_id",
        "treatment_sessions",
        ["condition_case_id"],
        schema="cancer",
    )
    op.create_index(
        "ix_treatment_sessions_patient_id",
        "treatment_sessions",
        ["patient_id"],
        schema="cancer",
    )

    op.create_table(
        "symptom_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("symptom_name", sa.String(120), nullable=False),
        sa.Column("severity_grade", sa.Integer(), nullable=False),
        sa.Column("onset_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("patient_note", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "severity_grade >= 1 AND severity_grade <= 5",
            name="severity_grade_range",
        ),
        schema="cancer",
    )
    op.create_index(
        "ix_cancer_symptom_reports_condition_case_id",
        "symptom_reports",
        ["condition_case_id"],
        schema="cancer",
    )
    op.create_index(
        "ix_cancer_symptom_reports_patient_id",
        "symptom_reports",
        ["patient_id"],
        schema="cancer",
    )

    op.create_table(
        "follow_ups",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("requested_tests", sa.JSON(), nullable=False),
        sa.Column("pending_result", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("care_task_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="cancer",
    )
    op.create_index(
        "ix_cancer_follow_ups_condition_case_id",
        "follow_ups",
        ["condition_case_id"],
        schema="cancer",
    )
    op.create_index(
        "ix_cancer_follow_ups_patient_id",
        "follow_ups",
        ["patient_id"],
        schema="cancer",
    )

    # ------------------------------------------------------------------
    # diabetes schema
    # ------------------------------------------------------------------
    op.create_table(
        "diabetes_cases",
        sa.Column("condition_case_id", sa.Uuid(), primary_key=True),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("diabetes_type", sa.String(32), nullable=False),
        sa.Column("diagnosis_date", sa.Date(), nullable=True),
        sa.Column("target_fasting_min", sa.Float(), nullable=True),
        sa.Column("target_fasting_max", sa.Float(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "target_fasting_min IS NULL OR target_fasting_min > 0",
            name="target_fasting_min_positive",
        ),
        sa.CheckConstraint(
            "target_fasting_max IS NULL OR target_fasting_max > 0",
            name="target_fasting_max_positive",
        ),
        sa.CheckConstraint(
            "target_fasting_min IS NULL OR target_fasting_max IS NULL "
            "OR target_fasting_max > target_fasting_min",
            name="target_fasting_range_valid",
        ),
        schema="diabetes",
    )
    op.create_index(
        "ix_diabetes_cases_patient_id",
        "diabetes_cases",
        ["patient_id"],
        schema="diabetes",
    )

    op.create_table(
        "monitoring_plans",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("frequency_instructions", sa.Text(), nullable=False),
        sa.Column("defined_by_clinician_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="diabetes",
    )
    op.create_index(
        "ix_monitoring_plans_condition_case_id",
        "monitoring_plans",
        ["condition_case_id"],
        schema="diabetes",
    )

    op.create_table(
        "glucose_readings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("value_mg_dl", sa.Float(), nullable=False),
        sa.Column("original_value", sa.Float(), nullable=False),
        sa.Column("original_unit", sa.String(16), nullable=False),
        sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("context", sa.String(32), nullable=False),
        sa.Column("source_device", sa.String(120), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("value_mg_dl > 0", name="glucose_value_mg_dl_positive"),
        sa.CheckConstraint("original_value > 0", name="glucose_original_value_positive"),
        schema="diabetes",
    )
    op.create_index(
        "ix_glucose_readings_condition_case_id",
        "glucose_readings",
        ["condition_case_id"],
        schema="diabetes",
    )
    op.create_index(
        "ix_glucose_readings_patient_id",
        "glucose_readings",
        ["patient_id"],
        schema="diabetes",
    )
    op.create_index(
        "ix_glucose_readings_measured_at",
        "glucose_readings",
        ["measured_at"],
        schema="diabetes",
    )

    op.create_table(
        "hba1c_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("value_percent", sa.Float(), nullable=False),
        sa.Column("test_date", sa.Date(), nullable=False),
        sa.Column("source_document_id", sa.Uuid(), nullable=True),
        sa.Column("observation_id", sa.Uuid(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("value_percent > 0", name="hba1c_value_positive"),
        schema="diabetes",
    )
    op.create_index(
        "ix_hba1c_records_condition_case_id",
        "hba1c_records",
        ["condition_case_id"],
        schema="diabetes",
    )
    op.create_index(
        "ix_hba1c_records_patient_id",
        "hba1c_records",
        ["patient_id"],
        schema="diabetes",
    )
    op.create_index("ix_hba1c_records_test_date", "hba1c_records", ["test_date"], schema="diabetes")

    op.create_table(
        "symptom_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("symptom_name", sa.String(120), nullable=False),
        sa.Column("severity_grade", sa.Integer(), nullable=False),
        sa.Column("onset_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("patient_note", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_by_role", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("severity_grade >= 1 AND severity_grade <= 5", name="severity_1_to_5"),
        schema="diabetes",
    )
    op.create_index(
        "ix_diabetes_symptom_reports_condition_case_id",
        "symptom_reports",
        ["condition_case_id"],
        schema="diabetes",
    )
    op.create_index(
        "ix_diabetes_symptom_reports_patient_id",
        "symptom_reports",
        ["patient_id"],
        schema="diabetes",
    )

    op.create_table(
        "follow_ups",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("condition_case_id", sa.Uuid(), nullable=False),
        sa.Column("patient_id", sa.Uuid(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("outstanding_test", sa.String(200), nullable=False),
        sa.Column("pending_result", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("assigned_clinician_id", sa.Uuid(), nullable=False),
        sa.Column("care_task_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="diabetes",
    )
    op.create_index(
        "ix_diabetes_follow_ups_condition_case_id",
        "follow_ups",
        ["condition_case_id"],
        schema="diabetes",
    )
    op.create_index(
        "ix_diabetes_follow_ups_patient_id",
        "follow_ups",
        ["patient_id"],
        schema="diabetes",
    )
    op.create_index(
        "ix_diabetes_follow_ups_due_date",
        "follow_ups",
        ["due_date"],
        schema="diabetes",
    )


def downgrade() -> None:
    op.drop_table("follow_ups", schema="diabetes")
    op.drop_table("symptom_reports", schema="diabetes")
    op.drop_table("hba1c_records", schema="diabetes")
    op.drop_table("glucose_readings", schema="diabetes")
    op.drop_table("monitoring_plans", schema="diabetes")
    op.drop_table("diabetes_cases", schema="diabetes")

    op.drop_table("follow_ups", schema="cancer")
    op.drop_table("symptom_reports", schema="cancer")
    op.drop_table("treatment_sessions", schema="cancer")
    op.drop_table("chemo_cycles", schema="cancer")
    op.drop_table("treatment_plans", schema="cancer")
    op.drop_table("cancer_cases", schema="cancer")

    op.drop_table("medication_review_flags", schema="medication")
    op.drop_table("dispense_events", schema="medication")
    op.drop_table("medication_case_links", schema="medication")
    op.drop_table("medication_statements", schema="medication")
    op.drop_table("prescription_lines", schema="medication")
    op.drop_table("prescriptions", schema="medication")
