import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Button } from './Button';
import { cn } from './cn';

export interface PaginationProps {
  /** From a Page<T>: `{items, total, limit, offset}`. */
  total: number;
  limit: number;
  offset: number;
  onOffsetChange: (offset: number) => void;
  className?: string;
}

/** Previous / next pagination for the `Page<T>` lists (admin, audit). */
export function Pagination({ total, limit, offset, onOffsetChange, className }: PaginationProps) {
  const { t } = useTranslation();
  if (total <= 0 || limit <= 0) return null;
  const from = Math.min(offset + 1, total);
  const to = Math.min(offset + limit, total);
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.max(1, Math.ceil(total / limit));
  return (
    <nav
      aria-label={t('ui.pagination.label')}
      className={cn('flex flex-wrap items-center justify-between gap-3', className)}
    >
      <p className="text-sm text-ink-600" aria-live="polite">
        {t('ui.pagination.range', { from, to, total })}
      </p>
      <div className="flex items-center gap-2">
        <Button
          variant="secondary"
          size="sm"
          leftIcon={ChevronLeft}
          disabled={offset <= 0}
          onClick={() => onOffsetChange(Math.max(0, offset - limit))}
        >
          {t('actions.previous')}
        </Button>
        <span className="px-1 text-sm text-ink-600 max-sm:sr-only">
          {t('ui.pagination.page', { page, pages })}
        </span>
        <Button
          variant="secondary"
          size="sm"
          rightIcon={ChevronRight}
          disabled={offset + limit >= total}
          onClick={() => onOffsetChange(offset + limit)}
        >
          {t('actions.next')}
        </Button>
      </div>
    </nav>
  );
}
