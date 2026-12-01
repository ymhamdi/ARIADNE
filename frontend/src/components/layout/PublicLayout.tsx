import { LayoutDashboard, LogIn } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link, Outlet } from 'react-router';

import { ButtonLink, Logo, SafetyNotice } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';

import { LanguageSwitcher } from './LanguageSwitcher';
import { SkipLink } from './SkipLink';

/** Layout of the public pages (landing, login, register): header, content, footer. */
export function PublicLayout() {
  const { t } = useTranslation();
  const { status, homePath } = useAuth();
  return (
    <div className="flex min-h-dvh flex-col bg-white">
      <SkipLink />
      <header className="sticky top-0 z-30 border-b border-ink-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          <Link to="/" aria-label={t('app.homeLink')} className="rounded-lg">
            <Logo size="sm" />
          </Link>
          <div className="flex items-center gap-2">
            <LanguageSwitcher compact className="sm:hidden" />
            <LanguageSwitcher className="hidden sm:inline-flex" />
            {status === 'authenticated' ? (
              <ButtonLink to={homePath} size="sm" leftIcon={LayoutDashboard}>
                {t('nav.mySpace')}
              </ButtonLink>
            ) : (
              <>
                <ButtonLink to="/login" variant="ghost" size="sm">
                  {t('nav.login')}
                </ButtonLink>
                <span className="hidden sm:inline-flex">
                  <ButtonLink to="/register" size="sm" leftIcon={LogIn}>
                    {t('nav.register')}
                  </ButtonLink>
                </span>
              </>
            )}
          </div>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="flex-1 outline-none">
        <Outlet />
      </main>
      <footer className="border-t border-ink-200 bg-ink-50">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 text-sm text-ink-600 sm:px-6 lg:px-8">
          <SafetyNotice variant="inline" />
          <div className="flex flex-col gap-1">
            <p>{t('footer.tagline')}</p>
            <p>
              {t('footer.data')} {t('footer.legal')}
            </p>
            <p className="font-medium text-ink-700">{t('footer.rights')}</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
