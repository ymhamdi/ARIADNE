import { useTranslation } from 'react-i18next';
import { isRouteErrorResponse, useRouteError } from 'react-router';

import { ErrorState, useDocumentTitle } from '@/components/ui';

/**
 * Error boundary of the route tree (render error, failed lazy chunk after a redeploy…). A plain
 * <a> is used for "home" so the app restarts from a clean state.
 */
export function RouteErrorBoundary() {
  const { t } = useTranslation();
  const error = useRouteError();
  useDocumentTitle(t('errors.routeTitle'));
  const notFound = isRouteErrorResponse(error) && error.status === 404;
  return (
    <div className="flex min-h-dvh items-center justify-center bg-ink-50 p-4">
      <div className="w-full max-w-lg">
        <ErrorState
          title={notFound ? t('notFound.title') : t('errors.routeTitle')}
          description={notFound ? t('notFound.description') : t('errors.routeDescription')}
          onRetry={() => window.location.reload()}
        />
        <p className="mt-4 text-center">
          <a
            href="/"
            className="inline-flex min-h-11 items-center text-sm font-semibold text-brand-700 underline underline-offset-2"
          >
            {t('nav.backHome')}
          </a>
        </p>
      </div>
    </div>
  );
}
