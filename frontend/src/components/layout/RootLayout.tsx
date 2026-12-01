import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { Outlet, ScrollRestoration, useLocation, useNavigation } from 'react-router';

import { PwaUpdateNotice } from './PwaUpdateNotice';

/**
 * Root route element: scroll restoration, a slim progress bar while a lazy page loads, focus moved
 * to <main> after each client-side navigation (screen readers start at the new content), and the
 * PWA update banner.
 */
export function RootLayout() {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const navigation = useNavigation();
  const firstRender = useRef(true);

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    document.getElementById('main-content')?.focus({ preventScroll: true });
  }, [pathname]);

  return (
    <>
      {navigation.state === 'loading' ? (
        <div
          role="progressbar"
          aria-label={t('ui.loading')}
          className="fixed inset-x-0 top-0 z-[70] h-1 overflow-hidden bg-brand-100"
        >
          <div className="h-full w-1/3 bg-brand-600 motion-safe:animate-progress" />
        </div>
      ) : null}
      <ScrollRestoration />
      <Outlet />
      <PwaUpdateNotice />
    </>
  );
}
