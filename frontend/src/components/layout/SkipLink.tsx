import { useTranslation } from 'react-i18next';

/** First focusable element of every layout: jumps to <main id="main-content">. */
export function SkipLink() {
  const { t } = useTranslation();
  return (
    <a
      href="#main-content"
      className="sr-only focus:not-sr-only focus:fixed focus:start-3 focus:top-3 focus:z-[80] focus:rounded-lg focus:bg-white focus:px-4 focus:py-3 focus:text-sm focus:font-semibold focus:text-brand-800 focus:shadow-overlay"
    >
      {t('nav.skipToContent')}
    </a>
  );
}
