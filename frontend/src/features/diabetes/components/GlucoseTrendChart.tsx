import React from "react";
import { Badge } from "@/components/ui";
import type {
  GlucoseReadingDTO,
  GlucoseTrendStatsDTO,
  TrendWindowDays,
} from "@/features/diabetes/types";

interface GlucoseTrendChartProps {
  readings: GlucoseReadingDTO[];
  trends: GlucoseTrendStatsDTO;
  windowDays: TrendWindowDays;
  onWindowChange: (days: TrendWindowDays) => void;
}

const CONTEXT_LABEL: Record<string, string> = {
  fasting: "Fasting",
  pre_meal: "Pre-meal",
  post_meal: "Post-meal",
  bedtime: "Bedtime",
  random: "Random",
};

export function GlucoseTrendChart({
  readings,
  trends,
  windowDays,
  onWindowChange,
}: GlucoseTrendChartProps) {
  const ordered = [...readings]
    .slice(0, 14)
    .sort((a, b) => new Date(a.measured_at).getTime() - new Date(b.measured_at).getTime());

  const values = ordered.map((r) => r.value_mg_dl);
  const targetMin = trends.target_min_mg_dl;
  const targetMax = trends.target_max_mg_dl;

  const minBound = Math.min(40, ...(values.length ? values : [60]), targetMin ?? 60);
  const maxBound = Math.max(240, ...(values.length ? values : [180]), targetMax ?? 180);
  const span = Math.max(1, maxBound - minBound);

  const width = 480;
  const height = 160;
  const padX = 24;
  const padY = 16;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const yFor = (val: number) => padY + plotH - ((val - minBound) / span) * plotH;
  const xFor = (idx: number, total: number) =>
    total <= 1 ? padX + plotW / 2 : padX + (idx / (total - 1)) * plotW;

  const points = ordered
    .map((r, i) => `${xFor(i, ordered.length).toFixed(1)},${yFor(r.value_mg_dl).toFixed(1)}`)
    .join(" ");

  return (
    <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Glucose trends</h3>
          <p className="text-xs text-slate-500">
            Descriptive {windowDays}-day summary (no automated insulin or dose recommendations)
          </p>
        </div>
        <div className="flex items-center gap-1" role="group" aria-label="Trend window">
          {([7, 14, 30] as const).map((days) => (
            <button
              key={days}
              type="button"
              onClick={() => onWindowChange(days)}
              aria-pressed={windowDays === days}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                windowDays === days
                  ? "bg-slate-900 text-white"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              {days}d
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <div className="rounded-md border border-slate-200 bg-white px-3 py-2">
          <div className="text-xs text-slate-500">Readings ({windowDays}d)</div>
          <div className="text-base font-semibold text-slate-900" data-testid="trend-count">
            {trends.reading_count}
          </div>
        </div>
        <div className="rounded-md border border-slate-200 bg-white px-3 py-2">
          <div className="text-xs text-slate-500">Average</div>
          <div className="text-base font-semibold text-slate-900" data-testid="trend-avg">
            {trends.avg_mg_dl !== null ? `${trends.avg_mg_dl} mg/dL` : "—"}
          </div>
          {trends.avg_mmol_l !== null && (
            <div className="text-xs text-slate-500">{trends.avg_mmol_l} mmol/L</div>
          )}
        </div>
        <div className="rounded-md border border-slate-200 bg-white px-3 py-2">
          <div className="text-xs text-slate-500">Min / Max</div>
          <div className="text-sm font-semibold text-slate-900" data-testid="trend-minmax">
            {trends.min_mg_dl !== null && trends.max_mg_dl !== null
              ? `${trends.min_mg_dl} – ${trends.max_mg_dl}`
              : "—"}
          </div>
        </div>
        <div className="rounded-md border border-slate-200 bg-white px-3 py-2">
          <div className="text-xs text-slate-500">Target range counts</div>
          {targetMin !== null || targetMax !== null ? (
            <div className="mt-0.5 flex flex-wrap gap-1">
              <Badge tone="success">{trends.in_range_count} in</Badge>
              {trends.below_range_count > 0 && (
                <Badge tone="warning">{trends.below_range_count} low</Badge>
              )}
              {trends.above_range_count > 0 && (
                <Badge tone="danger">{trends.above_range_count} high</Badge>
              )}
            </div>
          ) : (
            <div className="text-xs text-slate-500">Targets pending clinician setup</div>
          )}
        </div>
      </div>

      {ordered.length === 0 ? (
        <p className="py-4 text-center text-sm text-slate-500">
          No glucose readings recorded in this window yet.
        </p>
      ) : (
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-40 w-full rounded-md border border-slate-200 bg-white"
          role="img"
          aria-label={`Glucose trend chart showing ${ordered.length} readings`}
        >
          {targetMin !== null && targetMax !== null && (
            <rect
              x={padX}
              y={yFor(targetMax)}
              width={plotW}
              height={Math.max(2, yFor(targetMin) - yFor(targetMax))}
              fill="#dcfce7"
              opacity={0.75}
            />
          )}
          {ordered.length > 1 && (
            <polyline
              fill="none"
              stroke="#0284c7"
              strokeWidth="2.5"
              strokeLinejoin="round"
              points={points}
            />
          )}
          {ordered.map((r, i) => (
            <circle
              key={r.id}
              cx={xFor(i, ordered.length)}
              cy={yFor(r.value_mg_dl)}
              r={4}
              fill="#0369a1"
            >
              <title>{`${r.value_mg_dl} mg/dL (${CONTEXT_LABEL[r.context] ?? r.context})`}</title>
            </circle>
          ))}
        </svg>
      )}
    </div>
  );
}
