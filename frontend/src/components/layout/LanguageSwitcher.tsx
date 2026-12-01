import { ChevronDown, Languages } from 'lucide-react';
import { useId } from 'react';
import { useTranslation } from 'react-i18next';

import { cn } from '@/components/ui';
import { isSupportedLanguage, setLanguage, SUPPORTED_LANGUAGES } from '@/i18n';

export interface LanguageSwitcherProps {
  /** Narrow variant for phone headers: "FR / EN / AR", no icon. */
  compact?: boolean;
  /** Applied to the outer wrapper (safe for display utilities such as `hidden sm:block`). */
  className?: string;
}

/** FR / EN / AR (beta) — native select, remembered on this device. */
export function LanguageSwitcher({ compact = false, className }: LanguageSwitcherProps) {
  const { t, i18n } = useTranslation();
  const id = useId();
  const current = isSupportedLanguage(i18n.resolvedLanguage) ? i18n.resolvedLanguage : 'fr';
  return (
    <div className={className}>
      <div className="relative inline-flex items-center">
        <label htmlFor={id} className="sr-only">
          {t('language.label')}
        </label>
        {compact ? null : (
          <Languages
            aria-hidden
            className="pointer-events-none absolute start-2.5 size-4 text-ink-500"
          />
        )}
        <select
          id={id}
          value={current}
          title={t('language.label')}
          onChange={(event) => {
            const { value } = event.target;
            if (isSupportedLanguage(value)) void setLanguage(value);
          }}
          className={cn(
            'h-11 cursor-pointer appearance-none rounded-lg border border-ink-200 bg-white pe-8 text-sm font-semibold text-ink-700 transition-colors hover:border-ink-400',
            compact ? 'ps-3' : 'ps-8',
          )}
        >
          {SUPPORTED_LANGUAGES.map((lng) => (
            <option key={lng} value={lng} lang={lng}>
              {compact ? t(`language.short.${lng}`) : t(`language.${lng}`)}
            </option>
          ))}
        </select>
        <ChevronDown
          aria-hidden
          className="pointer-events-none absolute end-2.5 size-4 text-ink-500"
        />
      </div>
    </div>
  );
}
