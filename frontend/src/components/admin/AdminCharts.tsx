import { useTranslation } from 'react-i18next';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

import { formatDate } from '@/components/ui';
import { AI_KINDS, CENTER_VERIFICATIONS, ROLES, type AdminStats } from '@/types/api';

import { AXIS_TICK, CHART_COLORS, ChartCard } from './ChartCard';

const TOOLTIP_STYLE = {
  contentStyle: { borderRadius: 8, borderColor: CHART_COLORS.grid, fontSize: 13 },
  cursor: { fill: '#EDF2F2' },
} as const;

function HorizontalBars({
  data,
  name,
}: {
  data: { label: string; value: number }[];
  name: string;
}) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 24, bottom: 4, left: 4 }}>
        <CartesianGrid horizontal={false} stroke={CHART_COLORS.grid} />
        <XAxis
          type="number"
          allowDecimals={false}
          tick={AXIS_TICK}
          axisLine={false}
          tickLine={false}
        />
        <YAxis
          type="category"
          dataKey="label"
          width={150}
          tick={AXIS_TICK}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip {...TOOLTIP_STYLE} />
        <Bar
          dataKey="value"
          name={name}
          fill={CHART_COLORS.single}
          radius={[0, 4, 4, 0]}
          maxBarSize={22}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function UsersByRoleChart({ stats }: { stats: AdminStats }) {
  const { t } = useTranslation('admin');
  const data = ROLES.map((role) => ({
    label: t(`common:enum.Role.${role}`),
    value: stats.users_by_role[role] ?? 0,
  }));
  return (
    <ChartCard
      title={t('charts.usersByRole')}
      table={{
        headers: [t('charts.role'), t('charts.count')],
        rows: data.map((d) => [d.label, d.value]),
      }}
    >
      <HorizontalBars data={data} name={t('charts.count')} />
    </ChartCard>
  );
}

export function CentersByVerificationChart({ stats }: { stats: AdminStats }) {
  const { t } = useTranslation('admin');
  const data = CENTER_VERIFICATIONS.map((status) => ({
    label: t(`common:enum.CenterVerification.${status}`),
    value: stats.centers_by_verification[status] ?? 0,
  }));
  return (
    <ChartCard
      title={t('charts.centersByVerification')}
      description={t('charts.centersHint')}
      table={{
        headers: [t('charts.status'), t('charts.count')],
        rows: data.map((d) => [d.label, d.value]),
      }}
    >
      <HorizontalBars data={data} name={t('charts.count')} />
    </ChartCard>
  );
}

function latency(ms: number | null): string {
  if (ms === null) return '—';
  return ms >= 1000 ? `${(ms / 1000).toFixed(1).replace('.', ',')} s` : `${Math.round(ms)} ms`;
}

export function AICallsChart({ stats }: { stats: AdminStats }) {
  const { t } = useTranslation('admin');
  const byKind = new Map(stats.ai_by_kind.map((row) => [row.kind, row]));
  const data = AI_KINDS.map((kind) => {
    const row = byKind.get(kind);
    return {
      label: t(`common:enum.AIKind.${kind}`),
      short: t(`charts.aiShort.${kind}`),
      ok: row?.ok ?? 0,
      failed: row?.failed ?? 0,
      latency: latency(row?.avg_latency_ms ?? null),
    };
  });
  const okLabel = t('charts.aiOk');
  const failedLabel = t('charts.aiFailed');
  const noCalls = data.every((d) => d.ok + d.failed === 0);
  return (
    <ChartCard
      title={t('charts.aiCalls')}
      description={noCalls ? undefined : t('charts.aiLatency', {
        values: data.map((d) => `${d.label} ${d.latency}`).join(' · '),
      })}
      legend={
        noCalls
          ? undefined
          : [
              { label: okLabel, color: CHART_COLORS.primary },
              { label: failedLabel, color: CHART_COLORS.alert },
            ]
      }
      table={{
        headers: [t('charts.kind'), okLabel, failedLabel, t('charts.avgLatency')],
        rows: data.map((d) => [d.label, d.ok, d.failed, d.latency]),
      }}
    >
      {noCalls ? (
        <p className="flex h-full items-center justify-center text-sm text-ink-600">
          {t('charts.aiNone')}
        </p>
      ) : (
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: -16 }} barGap={2}>
          <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} />
          <XAxis dataKey="short" tick={AXIS_TICK} axisLine={false} tickLine={false} interval={0} />
          <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip {...TOOLTIP_STYLE} />
          <Bar
            dataKey="ok"
            name={okLabel}
            fill={CHART_COLORS.primary}
            radius={[4, 4, 0, 0]}
            maxBarSize={28}
          />
          <Bar
            dataKey="failed"
            name={failedLabel}
            fill={CHART_COLORS.alert}
            radius={[4, 4, 0, 0]}
            maxBarSize={28}
          />
        </BarChart>
      </ResponsiveContainer>
      )}
    </ChartCard>
  );
}

export function AuditActivityChart({ stats }: { stats: AdminStats }) {
  const { t } = useTranslation('admin');
  const data = stats.audit_last_7_days.map((day) => ({
    label: formatDate(day.date, 'dateShort'),
    total: day.total,
    denied: day.denied,
  }));
  const totalLabel = t('charts.auditTotal');
  const deniedLabel = t('charts.auditDenied');
  return (
    <ChartCard
      title={t('charts.audit')}
      description={t('charts.auditHint')}
      legend={[
        { label: totalLabel, color: CHART_COLORS.primary },
        { label: deniedLabel, color: CHART_COLORS.alert },
      ]}
      table={{
        headers: [t('charts.day'), totalLabel, deniedLabel],
        rows: data.map((d) => [d.label, d.total, d.denied]),
      }}
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: -16 }} barGap={2}>
          <CartesianGrid vertical={false} stroke={CHART_COLORS.grid} />
          <XAxis dataKey="label" tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
          <Tooltip {...TOOLTIP_STYLE} />
          <Bar
            dataKey="total"
            name={totalLabel}
            fill={CHART_COLORS.primary}
            radius={[4, 4, 0, 0]}
            maxBarSize={22}
          />
          <Bar
            dataKey="denied"
            name={deniedLabel}
            fill={CHART_COLORS.alert}
            radius={[4, 4, 0, 0]}
            maxBarSize={22}
          />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
