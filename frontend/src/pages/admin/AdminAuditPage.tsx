import { ScrollText } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { AUDIT_ACTIONS, useAuditText } from '@/components/sharing/auditText';
import { useDebouncedValue } from '@/components/sharing/useDebouncedValue';
import {
  Alert,
  Badge,
  DateText,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  PageHeader,
  Pagination,
  Select,
  Table,
} from '@/components/ui';
import { useAdminAudit } from '@/services/api/admin';
import { AUDIT_OUTCOMES, type AuditLogOut, type AuditOutcome } from '@/types/api';

const PAGE_SIZE = 25;

function positiveInt(value: string): number | undefined {
  const n = Number(value);
  return Number.isInteger(n) && n > 0 ? n : undefined;
}

function formatValue(value: unknown, yes: string, no: string): string {
  if (typeof value === 'boolean') return value ? yes : no;
  if (value === null || value === undefined) return '—';
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

function Details({ log }: { log: AuditLogOut }) {
  const { t } = useTranslation('admin');
  const entries = Object.entries(log.details ?? {});
  if (entries.length === 0) return <span className="text-ink-600">—</span>;
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5 text-xs">
      {entries.map(([key, value]) => (
        <div key={key} className="contents">
          <dt className="font-medium text-ink-600">
            {t(`audit.detailKeys.${key}`, { defaultValue: key })}
          </dt>
          <dd className="break-all text-ink-900">
            {formatValue(value, t('common:ui.yes'), t('common:ui.no'))}
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Platform audit trail (no medical content: ids, flags and reason codes only). */
export default function AdminAuditPage() {
  const { t } = useTranslation('admin');
  const { actionLabel, describe, resourceLabel } = useAuditText();
  const [action, setAction] = useState('');
  const [outcome, setOutcome] = useState<AuditOutcome | ''>('');
  const [actorId, setActorId] = useState('');
  const [patientId, setPatientId] = useState('');
  const [offset, setOffset] = useState(0);
  const actor = useDebouncedValue(actorId.trim());
  const patient = useDebouncedValue(patientId.trim());
  const filters = useMemo(
    () => ({
      action: action || undefined,
      outcome: outcome || undefined,
      actor_id: positiveInt(actor),
      patient_id: positiveInt(patient),
      limit: PAGE_SIZE,
      offset,
    }),
    [action, outcome, actor, patient, offset],
  );
  const audit = useAdminAudit(filters);
  const idError = (value: string) =>
    value.trim() !== '' && positiveInt(value.trim()) === undefined
      ? t('audit.idInvalid')
      : undefined;

  return (
    <>
      <PageHeader title={t('audit.title')} description={t('audit.intro')} />
      <div className="flex flex-col gap-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <FormField label={t('audit.action')}>
            <Select
              value={action}
              onChange={(event) => {
                setAction(event.target.value);
                setOffset(0);
              }}
              options={[
                { value: '', label: t('audit.allActions') },
                ...AUDIT_ACTIONS.map((code) => ({ value: code, label: actionLabel(code) })),
              ]}
            />
          </FormField>
          <FormField label={t('audit.outcome')}>
            <Select
              value={outcome}
              onChange={(event) => {
                const value = event.target.value;
                setOutcome(
                  (AUDIT_OUTCOMES as readonly string[]).includes(value)
                    ? (value as AuditOutcome)
                    : '',
                );
                setOffset(0);
              }}
              options={[
                { value: '', label: t('audit.allOutcomes') },
                ...AUDIT_OUTCOMES.map((o) => ({
                  value: o,
                  label: t(`common:enum.AuditOutcome.${o}`),
                })),
              ]}
            />
          </FormField>
          <FormField label={t('audit.actorId')} hint={t('audit.idHint')} error={idError(actorId)}>
            <Input
              inputMode="numeric"
              value={actorId}
              onChange={(event) => {
                setActorId(event.target.value);
                setOffset(0);
              }}
            />
          </FormField>
          <FormField
            label={t('audit.patientId')}
            hint={t('audit.idHint')}
            error={idError(patientId)}
          >
            <Input
              inputMode="numeric"
              value={patientId}
              onChange={(event) => {
                setPatientId(event.target.value);
                setOffset(0);
              }}
            />
          </FormField>
        </div>
        <Alert variant="info">{t('audit.privacy')}</Alert>
        {audit.isPending ? (
          <LoadingState />
        ) : audit.isError ? (
          <ErrorState
            error={audit.error}
            onRetry={() => void audit.refetch()}
            retrying={audit.isFetching}
          />
        ) : (
          <>
            <Table
              caption={t('audit.title')}
              rows={audit.data.items}
              getRowKey={(log) => log.id}
              empty={<EmptyState icon={ScrollText} title={t('audit.empty')} />}
              columns={[
                {
                  key: 'event',
                  header: t('audit.col.event'),
                  primary: true,
                  cell: (log) => (
                    <span className="flex flex-col">
                      <span className="font-semibold text-ink-900">{describe(log)}</span>
                      <code className="text-xs text-ink-600">{log.action}</code>
                    </span>
                  ),
                },
                {
                  key: 'date',
                  header: t('audit.col.date'),
                  cell: (log) => <DateText value={log.created_at} format="datetime" />,
                },
                {
                  key: 'actor',
                  header: t('audit.col.actor'),
                  cell: (log) =>
                    log.actor_id === null
                      ? t('audit.system')
                      : `${log.actor_name ?? '—'} (${log.actor_role ? t(`common:enum.Role.${log.actor_role}`) : '?'}, n° ${log.actor_id})`,
                },
                {
                  key: 'resource',
                  header: t('audit.col.resource'),
                  cell: (log) => (
                    <span className="flex flex-col text-sm">
                      <span>{resourceLabel(log) ?? '—'}</span>
                      {log.patient_id !== null ? (
                        <span className="text-ink-600">
                          {t('audit.patientRef', { id: log.patient_id })}
                        </span>
                      ) : null}
                    </span>
                  ),
                },
                {
                  key: 'outcome',
                  header: t('audit.col.outcome'),
                  cell: (log) => (
                    <Badge
                      tone={
                        log.outcome === 'denied'
                          ? 'danger'
                          : log.outcome === 'error'
                            ? 'warning'
                            : 'success'
                      }
                    >
                      {t(`common:enum.AuditOutcome.${log.outcome}`)}
                    </Badge>
                  ),
                },
                {
                  key: 'details',
                  header: t('audit.col.details'),
                  cell: (log) => <Details log={log} />,
                },
              ]}
            />
            <Pagination
              total={audit.data.total}
              limit={audit.data.limit}
              offset={audit.data.offset}
              onOffsetChange={setOffset}
            />
          </>
        )}
      </div>
    </>
  );
}
