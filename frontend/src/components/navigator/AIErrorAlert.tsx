import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { Alert } from '@/components/ui';
import { toApiError } from '@/services/http';

import { getAIFailureCode } from './aiErrors';

export interface AIErrorAlertProps {
  error: unknown;
  /** Non-AI path offered to the user (structured search, manual organisation…). */
  actions?: ReactNode;
  children?: ReactNode;
  className?: string;
}

/**
 * Explicit AI failure message (503 ai_unavailable / ai_model_missing, 504 ai_timeout,
 * 502 ai_invalid_output, client timeout). It states that nothing was invented in place of the AI.
 */
export function AIErrorAlert({ error, actions, children, className }: AIErrorAlertProps) {
  const { t } = useTranslation('navigator');
  const code = getAIFailureCode(error);
  return (
    <Alert
      variant="danger"
      live
      title={code ? t(`aiErrors.${code}.title`) : t('aiErrors.generic.title')}
      actions={actions}
      className={className}
    >
      <p>{code ? t(`aiErrors.${code}.body`) : toApiError(error).message}</p>
      {code ? <p className="mt-1">{t('aiErrors.noFakeResults')}</p> : null}
      {children}
    </Alert>
  );
}
