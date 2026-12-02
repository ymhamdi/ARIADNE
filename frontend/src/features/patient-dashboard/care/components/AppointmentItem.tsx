import React from "react";
import { MapPin, Video } from "lucide-react";
import { Tag } from "@/features/patient-dashboard/components/workspace/primitives";
import { DISPLAY } from "@/features/patient-dashboard/components/workspace/tokens";
import { APPOINTMENT_STATUS_LABELS, appointmentWhen } from "@/features/patient-dashboard/care/format";
import type { AppointmentDTO } from "@/features/patient-dashboard/care/types";

/** A scheduled visit: a date tile, the time, and where or how it happens. */
export function AppointmentItem({
  appointment,
  now,
  compact = false,
}: {
  appointment: AppointmentDTO;
  now?: Date;
  compact?: boolean;
}) {
  const when = appointmentWhen(appointment, now);
  const titleId = `appointment-${appointment.id}`;
  const telehealth = appointment.channel === "telehealth";
  const confirmed = appointment.status === "confirmed";

  return (
    <article aria-labelledby={titleId} className="flex gap-4">
      <div
        aria-hidden="true"
        className={`flex shrink-0 flex-col items-center justify-center rounded-lg border border-stone-200/80 bg-white text-center ${
          compact ? "h-14 w-12" : "h-16 w-14"
        }`}
      >
        <span className="text-[10px] font-semibold uppercase tracking-[0.1em] text-brand-700">{when?.month}</span>
        <span className={`${DISPLAY} font-medium leading-none text-stone-900 ${compact ? "text-xl" : "text-2xl"}`}>
          {when?.day}
        </span>
      </div>
      <div className="min-w-0 flex-1 space-y-1">
        <p className="text-xs text-stone-500">
          {when?.relative && <span className="font-medium text-stone-700">{when.relative} · </span>}
          <time dateTime={appointment.start_at}>
            {when ? `${when.long}, ${when.time}` : "Date not available"}
          </time>
          {" · "}
          {appointment.duration_minutes} min
        </p>
        <h3 id={titleId} className="text-[15px] font-medium leading-snug text-stone-900">
          {appointment.reason ?? "Appointment"}
        </h3>
        <p className="flex items-center gap-1.5 text-sm text-stone-600">
          {telehealth ? (
            <Video aria-hidden="true" className="h-3.5 w-3.5 text-stone-400" />
          ) : (
            <MapPin aria-hidden="true" className="h-3.5 w-3.5 text-stone-400" />
          )}
          {telehealth ? "Video call" : (appointment.location ?? "Location to be confirmed")}
        </p>
        {!compact && (
          <div className="flex flex-wrap gap-2 pt-1">
            <Tag tone={confirmed ? "teal" : "neutral"}>{APPOINTMENT_STATUS_LABELS[appointment.status]}</Tag>
            {appointment.condition_case_id && <Tag>Linked to a condition follow-up</Tag>}
          </div>
        )}
      </div>
    </article>
  );
}
