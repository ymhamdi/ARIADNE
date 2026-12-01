import { cn } from './cn';

/**
 * WASSEL CARE mark: a "W" path linking two care points under a bridge arc ("wassel" means
 * "connect" in Arabic). Same drawing as public/favicon.svg and the PWA icons.
 */
export function LogoMark({ className, title }: { className?: string; title?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      className={cn('shrink-0', className)}
      role={title ? 'img' : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      focusable="false"
    >
      <rect width="64" height="64" rx="16" fill="#0A3D40" />
      <path
        d="M14 25Q32 9 50 25"
        fill="none"
        stroke="#9FE0CB"
        strokeWidth="3.5"
        strokeLinecap="round"
      />
      <path
        d="M14 25L22.5 45L32 31L41.5 45L50 25"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth="5.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="14" cy="25" r="4.5" fill="#9FE0CB" />
      <circle cx="50" cy="25" r="4.5" fill="#9FE0CB" />
    </svg>
  );
}

const sizes = {
  sm: { mark: 'size-8', text: 'text-base' },
  md: { mark: 'size-9', text: 'text-lg' },
  lg: { mark: 'size-12', text: 'text-2xl' },
} as const;

export interface LogoProps {
  /** Surface the logo sits on. */
  tone?: 'light' | 'dark';
  size?: keyof typeof sizes;
  showWordmark?: boolean;
  className?: string;
}

/** Mark + "WASSEL CARE" wordmark (the wordmark is the accessible name). */
export function Logo({ tone = 'light', size = 'md', showWordmark = true, className }: LogoProps) {
  return (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <LogoMark className={sizes[size].mark} title={showWordmark ? undefined : 'WASSEL CARE'} />
      {showWordmark ? (
        <span
          className={cn(
            'leading-none font-bold tracking-tight whitespace-nowrap',
            sizes[size].text,
            tone === 'dark' ? 'text-white' : 'text-brand-900',
          )}
        >
          WASSEL{' '}
          <span
            className={cn('font-semibold', tone === 'dark' ? 'text-mint-300' : 'text-brand-600')}
          >
            CARE
          </span>
        </span>
      ) : null}
    </span>
  );
}
