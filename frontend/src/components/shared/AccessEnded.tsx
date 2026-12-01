import { ArrowLeft, LockKeyhole } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { ButtonLink, EmptyState } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { isApiError } from '@/services/http';

/** True for the answers of a revoked / expired / never-granted access (404 on purpose). */
export function isAccessEndedError(error: unknown): boolean {
  return (
    isApiError(error) &&
    (error.code === 'no_active_grant' ||
      error.code === 'document_not_found' ||
      error.code === 'preparation_not_found' ||
      error.code === 'not_found')
  );
}

/** Explains that the patient's consent no longer covers this item and offers the way back. */
export function AccessEnded({ kind }: { kind: 'patient' | 'document' }) {
  const { t } = useTranslation('shared');
  const { homePath } = useAuth();
  return (
    <EmptyState
      icon={LockKeyhole}
      title={t(`ended.${kind}Title`)}
      description={t(`ended.${kind}Description`)}
      action={
        <ButtonLink to={homePath} leftIcon={ArrowLeft} variant="secondary">
          {t('ended.back')}
        </ButtonLink>
      }
    />
  );
}
