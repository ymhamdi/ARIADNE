import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { cn } from './cn';
import { EmptyState } from './EmptyState';

export interface TableColumn<T> {
  key: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  /** Label shown before the value on phone cards (defaults to `header` when it is a string). */
  mobileLabel?: string;
  /** Rendered as the card title on phones (no label). Use it for the main column. */
  primary?: boolean;
  hideOnMobile?: boolean;
  align?: 'start' | 'end' | 'center';
  className?: string;
}

export interface TableProps<T> {
  /** Accessible caption (visually hidden unless captionVisible). */
  caption: string;
  captionVisible?: boolean;
  columns: TableColumn<T>[];
  rows: readonly T[];
  getRowKey: (row: T) => string | number;
  /** Shown instead of the table when there is no row. */
  empty?: ReactNode;
  className?: string;
}

const alignments = { start: 'text-start', end: 'text-end', center: 'text-center' } as const;

/**
 * Responsive data table: a real <table> from the `md` breakpoint, stacked cards on phones (same
 * DOM, explicit ARIA roles keep the table semantics when CSS changes the display).
 */
export function Table<T>({
  caption,
  captionVisible = false,
  columns,
  rows,
  getRowKey,
  empty,
  className,
}: TableProps<T>) {
  const { t } = useTranslation();
  if (rows.length === 0) {
    return <>{empty ?? <EmptyState compact title={t('ui.table.empty')} />}</>;
  }
  return (
    <div
      className={cn(
        'md:overflow-x-auto md:rounded-xl md:border md:border-ink-200 md:bg-white md:shadow-card',
        className,
      )}
    >
      <table role="table" className="w-full border-collapse text-sm max-md:block">
        <caption
          className={cn(
            captionVisible
              ? 'px-4 py-3 text-start text-base font-semibold text-ink-900 max-md:block max-md:px-0'
              : 'sr-only',
          )}
        >
          {caption}
        </caption>
        <thead role="rowgroup" className="bg-ink-50 max-md:sr-only">
          <tr role="row" className="border-b border-ink-200">
            {columns.map((column) => (
              <th
                key={column.key}
                role="columnheader"
                scope="col"
                className={cn(
                  'px-4 py-3 text-xs font-semibold tracking-wide text-ink-600 uppercase',
                  alignments[column.align ?? 'start'],
                )}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody role="rowgroup" className="max-md:block max-md:space-y-3">
          {rows.map((row) => (
            <tr
              key={getRowKey(row)}
              role="row"
              className={cn(
                'border-b border-ink-100 last:border-b-0 hover:bg-brand-50/50',
                'max-md:block max-md:rounded-xl max-md:border max-md:border-ink-200 max-md:bg-white max-md:p-4 max-md:shadow-card max-md:last:border-b',
              )}
            >
              {columns.map((column) => {
                const label =
                  column.mobileLabel ?? (typeof column.header === 'string' ? column.header : '');
                return (
                  <td
                    key={column.key}
                    role="cell"
                    data-label={label}
                    className={cn(
                      'px-4 py-3 align-middle text-ink-800',
                      alignments[column.align ?? 'start'],
                      'max-md:flex max-md:items-start max-md:justify-between max-md:gap-4 max-md:px-0 max-md:py-1.5 max-md:text-end',
                      column.primary
                        ? 'max-md:pb-2 max-md:text-start max-md:text-base max-md:font-semibold max-md:text-ink-900'
                        : 'max-md:before:shrink-0 max-md:before:text-start max-md:before:text-xs max-md:before:font-medium max-md:before:text-ink-600 max-md:before:content-[attr(data-label)]',
                      column.hideOnMobile && 'max-md:hidden',
                      column.className,
                    )}
                  >
                    {column.cell(row)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
