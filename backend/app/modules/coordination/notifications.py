"""Notification templates owned by Care Coordination.

`Notification.payload_json` carries identifiers only (no PHI). The delivery worker (not built
yet) renders these texts after re-checking that the recipient may still see the referenced
task or document. Wording rules (AGENTS.md rule 4): never "missed", "late", "failed to" or
"non-compliant" — only "unknown" and "please confirm".
"""

from dataclasses import dataclass
from enum import Enum


class NotificationTemplate(str, Enum):
    CARE_TASK_DUE_REMINDER = "care_task_due_reminder"
    CARE_TASK_STATUS_UNKNOWN = "care_task_status_unknown"
    CARE_TASK_CONFIRM_OUTCOME = "care_task_confirm_outcome"
    DOCUMENT_NEEDS_MANUAL_REVIEW = "document_needs_manual_review"


@dataclass(frozen=True)
class TemplateText:
    audience: str
    title: str
    body: str


TEMPLATE_TEXTS: dict[NotificationTemplate, TemplateText] = {
    NotificationTemplate.CARE_TASK_DUE_REMINDER: TemplateText(
        audience="patient",
        title="Upcoming follow-up",
        body="Reminder: {task_title} is planned for {due_at}.",
    ),
    NotificationTemplate.CARE_TASK_STATUS_UNKNOWN: TemplateText(
        audience="clinician",
        title="Follow-up status unknown",
        body=(
            "The due date of '{task_title}' has passed and no outcome was recorded. "
            "The status is unknown; please confirm with the patient or re-schedule."
        ),
    ),
    NotificationTemplate.CARE_TASK_CONFIRM_OUTCOME: TemplateText(
        audience="patient",
        title="Can you confirm a follow-up?",
        body=(
            "Did '{task_title}' take place? Let your care team know so your plan stays up to "
            "date. If it has not happened yet, they can help you re-schedule it."
        ),
    ),
    NotificationTemplate.DOCUMENT_NEEDS_MANUAL_REVIEW: TemplateText(
        audience="uploader",
        title="Document needs a manual check",
        body=(
            "A document could not be read automatically. It is stored safely; "
            "please review it or enter the key details by hand."
        ),
    ),
}
