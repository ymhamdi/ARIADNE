import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';

import type { AuditLogOut } from '@/types/api';

/** "sharing.grant.create" → "sharing_grant_create" (i18next uses "." as key separator). */
export function auditKey(code: string): string {
  return code.replace(/\./g, '_');
}

function detailString(log: AuditLogOut, key: string): string | null {
  const value = log.details?.[key];
  return typeof value === 'string' ? value : null;
}

/**
 * Human-readable French labels for audit events (`sharing:audit.*`). Audit details never contain
 * medical content: only ids, flags and reason codes.
 */
export function useAuditText() {
  const { t } = useTranslation('sharing');

  const actionLabel = useCallback(
    (code: string) => t(`audit.actions.${auditKey(code)}`, { defaultValue: code }),
    [t],
  );

  /** "Consultation d'un document partagé" or, for a refusal, "Accès refusé : … (motif)". */
  const describe = useCallback(
    (log: AuditLogOut) => {
      if (log.action !== 'access.denied') return actionLabel(log.action);
      const attempted = detailString(log, 'attempted_action');
      const reason = detailString(log, 'reason');
      return t('audit.denied', {
        attempted: attempted ? actionLabel(attempted) : t('audit.unknownAction'),
        reason: reason
          ? t(`audit.reasons.${reason}`, { defaultValue: reason })
          : t('audit.unknownReason'),
      });
    },
    [actionLabel, t],
  );

  const resourceLabel = useCallback(
    (log: AuditLogOut) => {
      if (!log.resource_type) return null;
      const type = t(`audit.resources.${log.resource_type}`, { defaultValue: log.resource_type });
      return log.resource_id === null ? type : `${type} n° ${log.resource_id}`;
    },
    [t],
  );

  return { actionLabel, describe, resourceLabel };
}

/** Every known action code, for filters (admin audit page). */
export const AUDIT_ACTIONS = [
  'auth.register',
  'auth.login',
  'auth.login_failed',
  'auth.logout',
  'user.update',
  'user.password_change',
  'user.delete',
  'document.upload',
  'document.update',
  'document.download',
  'document.delete',
  'ai.navigator',
  'ai.document_summary',
  'ai.consultation_prep',
  'sharing.grant.create',
  'sharing.grant.update',
  'sharing.grant.revoke',
  'shared.patient.list',
  'shared.patient.view',
  'shared.access_history.view',
  'shared.document.view',
  'shared.document.download',
  'shared.preparation.view',
  'shared.followup.view',
  'shared.careplan.create',
  'access.denied',
  'admin.user.update',
  'admin.doctor.verification',
  'admin.center.create',
  'admin.center.update',
  'admin.center.deactivate',
  'admin.center.verification',
  'admin.service.create',
  'admin.service.update',
  'admin.service.deactivate',
] as const;
