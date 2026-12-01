import { ArrowLeft } from 'lucide-react';
import { useEffect, type ReactNode } from 'react';
import { Link } from 'react-router';

import { cn } from './cn';

const APP_NAME = 'WASSEL CARE';

/** Sets `document.title` to "<title> · WASSEL CARE" while the component is mounted. */
export function useDocumentTitle(title: string | null | undefined): void {
  useEffect(() => {
    if (!title) return undefined;
    const previous = document.title;
    document.title = `${title} · ${APP_NAME}`;
    return () => {
      document.title = previous;
    };
  }, [title]);
}

export interface PageHeaderProps {
  /** Page h1 (also used for the browser tab title). */
  title: string;
  description?: ReactNode;
  /** Small label above the title (e.g. a badge or the section name). */
  eyebrow?: ReactNode;
  /** Primary actions of the page (ButtonLink, Button…). */
  actions?: ReactNode;
  /** "Back" link shown above the title. */
  back?: { to: string; label: string };
  /** Overrides the tab title; `false` leaves document.title alone. */
  documentTitle?: string | false;
  className?: string;
}

export function PageHeader({
  title,
  description,
  eyebrow,
  actions,
  back,
  documentTitle,
  className,
}: PageHeaderProps) {
  useDocumentTitle(documentTitle === false ? null : (documentTitle ?? title));
  return (
    <header className={cn('mb-6 flex flex-col gap-4 sm:mb-8', className)}>
      {back ? (
        <Link
          to={back.to}
          className="inline-flex min-h-11 w-fit items-center gap-1.5 text-sm font-medium text-brand-700 hover:text-brand-900"
        >
          <ArrowLeft aria-hidden className="size-4 rtl:-scale-x-100" />
          {back.label}
        </Link>
      ) : null}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 max-w-3xl">
          {eyebrow ? <div className="mb-2">{eyebrow}</div> : null}
          <h1 className="text-2xl font-semibold tracking-tight text-brand-900 sm:text-3xl">
            {title}
          </h1>
          {description ? (
            <div className="mt-2 text-base leading-relaxed text-ink-600">{description}</div>
          ) : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
    </header>
  );
}
