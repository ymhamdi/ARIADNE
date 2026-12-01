import type { ReactNode } from 'react';

import { Card, cn, LogoMark } from '@/components/ui';

export interface AuthFrameProps {
  title: string;
  subtitle?: string;
  children: ReactNode;
  /** Links under the card ("Pas encore de compte ? …"). */
  footer?: ReactNode;
  /** Extra content under the footer (e.g. demo accounts). */
  aside?: ReactNode;
  wide?: boolean;
}

/** Centred card layout shared by the login and registration pages. */
export function AuthFrame({
  title,
  subtitle,
  children,
  footer,
  aside,
  wide = false,
}: AuthFrameProps) {
  return (
    <div className="bg-linear-to-b from-brand-50 via-white to-white">
      <div className={cn('mx-auto px-4 py-10 sm:px-6 sm:py-14', wide ? 'max-w-3xl' : 'max-w-md')}>
        <div className="mb-6 text-center">
          <LogoMark className="mx-auto size-12" />
          <h1 className="mt-4 text-2xl font-semibold tracking-tight text-brand-900 sm:text-3xl">
            {title}
          </h1>
          {subtitle ? <p className="mt-2 text-base text-ink-600">{subtitle}</p> : null}
        </div>
        <Card padding="lg">{children}</Card>
        {footer ? <div className="mt-6 text-center text-sm text-ink-700">{footer}</div> : null}
        {aside ? <div className="mt-6">{aside}</div> : null}
      </div>
    </div>
  );
}
