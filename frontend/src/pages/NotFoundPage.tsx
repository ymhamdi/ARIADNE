import { ArrowLeft } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { ButtonLink, LogoMark, useDocumentTitle } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';

export default function NotFoundPage() {
  const { t } = useTranslation();
  const { status, homePath } = useAuth();
  useDocumentTitle(t('notFound.title'));
  const signedIn = status === 'authenticated';
  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="flex min-h-dvh flex-col items-center justify-center bg-ink-50 px-4 py-16 text-center outline-none"
    >
      <LogoMark className="size-14" />
      <p className="mt-8 text-sm font-semibold tracking-wide text-brand-600 uppercase">
        {t('notFound.code')}
      </p>
      <h1 className="mt-2 text-3xl font-semibold tracking-tight text-brand-900 sm:text-4xl">
        {t('notFound.title')}
      </h1>
      <p className="mt-3 max-w-md text-base text-ink-600">{t('notFound.description')}</p>
      <ButtonLink to={signedIn ? homePath : '/'} leftIcon={ArrowLeft} className="mt-8">
        {signedIn ? t('notFound.backToSpace') : t('nav.backHome')}
      </ButtonLink>
    </main>
  );
}
