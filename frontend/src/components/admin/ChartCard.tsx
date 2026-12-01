import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { Card, CardHeader } from '@/components/ui';

/** Series colours validated with the dataviz palette checker (CVD-safe pair on white). */
export const CHART_COLORS = {
  single: '#137F80', // brand-600: one series, identity given by the title
  primary: '#1D5FA8', // info: "total" / "réussis"
  alert: '#B42318', // danger: "refusés" / "échecs"
  grid: '#D9E2E3', // ink-200
  axis: '#3A4F53', // ink-600
} as const;

export const AXIS_TICK = { fill: CHART_COLORS.axis, fontSize: 12 } as const;

export interface ChartCardProps {
  title: string;
  description?: string;
  /** Visible legend (≥ 2 series): identity never relies on colour alone. */
  legend?: { label: string; color: string }[];
  /** Data table alternative to the chart. */
  table: { headers: string[]; rows: (string | number)[][] };
  children: ReactNode;
}

/** Chart + legend + "Afficher les données" table view for screen readers and print. */
export function ChartCard({ title, description, legend, table, children }: ChartCardProps) {
  const { t } = useTranslation('admin');
  return (
    <Card as="section" aria-label={title} className="flex flex-col">
      <CardHeader title={title} description={description} titleAs="h3" />
      {legend && legend.length > 1 ? (
        <ul
          className="mb-2 flex flex-wrap gap-4 text-sm text-ink-700"
          aria-label={t('charts.legend')}
        >
          {legend.map((item) => (
            <li key={item.label} className="flex items-center gap-2">
              <span
                aria-hidden
                className="size-3 rounded-sm"
                style={{ backgroundColor: item.color }}
              />
              {item.label}
            </li>
          ))}
        </ul>
      ) : null}
      <div className="h-60 w-full" aria-hidden>
        {children}
      </div>
      <details className="mt-3 text-sm">
        <summary className="flex min-h-11 cursor-pointer items-center font-medium text-brand-700">
          {t('charts.showData')}
        </summary>
        <div className="overflow-x-auto">
          <table className="w-full text-start">
            <caption className="sr-only">{title}</caption>
            <thead>
              <tr className="border-b border-ink-200 text-ink-600">
                {table.headers.map((header) => (
                  <th key={header} scope="col" className="py-2 pe-3 text-start font-medium">
                    {header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, index) => (
                <tr key={index} className="border-b border-ink-100">
                  {row.map((cell, cellIndex) => (
                    <td key={cellIndex} className="py-1.5 pe-3 text-ink-900 tabular-nums">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </Card>
  );
}
