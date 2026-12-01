import { ShieldCheck, ShieldX } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge, DateText, cn } from '@/components/ui';
import type { AuditLogOut } from '@/types/api';

import { useAuditText } from './auditText';

export interface AuditEventListProps {
  events: readonly AuditLogOut[];
  /** Id of the signed-in user: their own actions read "Vous". */
  meId: number;
  /** Optional readable name for a resource (e.g. the patient's own document titles). */
  resourceName?: (log: AuditLogOut) => string | null;
  label: string;
}

/** Audit events as plain French sentences; refusals are highlighted. */
export function AuditEventList({ events, meId, resourceName, label }: AuditEventListProps) {
  const { t } = useTranslation('sharing');
  const { describe, resourceLabel } = useAuditText();
  return (
    <ol className="flex flex-col gap-2" aria-label={label}>
      {events.map((log) => {
        const denied = log.outcome === 'denied';
        const Icon = denied ? ShieldX : ShieldCheck;
        const actor =
          log.actor_id === meId
            ? t('audit.you')
            : log.actor_name
              ? `${log.actor_name}${log.actor_role ? ` (${t(`common:enum.Role.${log.actor_role}`)})` : ''}`
              : t('audit.system');
        const resource = resourceName?.(log) ?? resourceLabel(log);
        return (
          <li
            key={log.id}
            className={cn(
              'flex items-start gap-3 rounded-xl border bg-white p-3 sm:p-4',
              denied ? 'border-danger-100 border-s-4 border-s-danger' : 'border-ink-200',
            )}
          >
            <Icon
              aria-hidden
              className={cn('mt-0.5 size-5 shrink-0', denied ? 'text-danger' : 'text-brand-600')}
            />
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink-900">
                <span className="font-semibold">{actor}</span> — {describe(log)}
              </p>
              <p className="text-sm text-ink-600">
                <DateText value={log.created_at} format="datetime" />
                {resource ? <> · {resource}</> : null}
              </p>
            </div>
            <Badge tone={denied ? 'danger' : log.outcome === 'error' ? 'warning' : 'success'}>
              {t(`common:enum.AuditOutcome.${log.outcome}`)}
            </Badge>
          </li>
        );
      })}
    </ol>
  );
}
