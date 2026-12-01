import { Phone, ShieldPlus } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Alert } from './Alert';
import { buttonClasses } from './Button';
import { cn } from './cn';

export interface SafetyNoticeProps {
  /**
   * banner: one-line strip (every signed-in screen, rendered by AppShell) · inline: text line for
   * forms and footers · prominent: highlighted block (e.g. navigator `emergency_info` notice).
   */
  variant?: 'banner' | 'inline' | 'prominent';
  className?: string;
}

/**
 * Static safety notice: prototype of healthcare navigation and coordination, not a medical
 * device, cannot assess urgency — emergency 190 (SAMU). A fixed message, never an assessment.
 */
export function SafetyNotice({ variant = 'banner', className }: SafetyNoticeProps) {
  const { t } = useTranslation();

  if (variant === 'prominent') {
    return (
      <Alert
        variant="safety"
        title={t('safety.title')}
        className={className}
        actions={
          <a href="tel:190" className={buttonClasses({ variant: 'danger', size: 'sm' })}>
            <Phone aria-hidden className="size-4" />
            {t('safety.emergencyCall')}
          </a>
        }
      >
        {t('safety.prominentBody')}
      </Alert>
    );
  }

  const emergency = (
    <a
      href="tel:190"
      className="font-semibold whitespace-nowrap text-danger-700 underline underline-offset-2 hover:text-danger"
    >
      {t('safety.emergency')}
    </a>
  );

  if (variant === 'inline') {
    return (
      <p className={cn('flex items-start gap-2 text-sm text-ink-700', className)}>
        <ShieldPlus aria-hidden className="mt-0.5 size-4 shrink-0 text-brand-700" />
        <span>
          {t('safety.notice')} {emergency}
        </span>
      </p>
    );
  }

  return (
    <div
      role="note"
      aria-label={t('safety.label')}
      className={cn('border-b border-brand-100 bg-brand-50 text-ink-700', className)}
    >
      <p className="mx-auto flex max-w-6xl items-start gap-2 px-4 py-2 text-xs leading-relaxed sm:px-6 sm:text-sm lg:px-8">
        <ShieldPlus aria-hidden className="mt-0.5 size-4 shrink-0 text-brand-700" />
        <span>
          {t('safety.notice')} {emergency}
        </span>
      </p>
    </div>
  );
}
