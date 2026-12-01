import { Ban, Pencil, Stethoscope, UserRound } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge, Button, DateText, type BadgeTone } from '@/components/ui';
import type { GrantOut, GrantStatus } from '@/types/api';

export const GRANT_STATUS_TONE: Record<GrantStatus, BadgeTone> = {
  active: 'success',
  expired: 'warning',
  revoked: 'neutral',
};

function Flag({ on, label }: { on: boolean; label: string }) {
  const { t } = useTranslation('sharing');
  return (
    <li className="flex items-center justify-between gap-3 py-1.5">
      <span className="text-ink-700">{label}</span>
      <Badge tone={on ? 'brand' : 'neutral'}>{on ? t('card.allowed') : t('card.notAllowed')}</Badge>
    </li>
  );
}

export interface GrantCardProps {
  grant: GrantOut;
  onEdit?: (grant: GrantOut) => void;
  onRevoke?: (grant: GrantOut) => void;
}

/** One consent: who, what, which rights, until when — with edit / revoke for active grants. */
export function GrantCard({ grant, onEdit, onRevoke }: GrantCardProps) {
  const { t } = useTranslation('sharing');
  const isDoctor = grant.grantee.role === 'doctor';
  const RoleIcon = isDoctor ? Stethoscope : UserRound;
  const active = grant.status === 'active';
  return (
    <article
      className="rounded-xl border border-ink-200 bg-white p-4 shadow-card sm:p-5"
      aria-labelledby={`grant-${grant.id}-title`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <span
            aria-hidden
            className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700"
          >
            <RoleIcon className="size-5" />
          </span>
          <div className="min-w-0">
            <h3 id={`grant-${grant.id}-title`} className="text-lg font-semibold text-ink-900">
              {grant.grantee.full_name}
            </h3>
            <p className="text-sm text-ink-600">
              {[t(`common:enum.Role.${grant.grantee.role}`), grant.grantee.specialty_name]
                .filter(Boolean)
                .join(' · ')}
            </p>
          </div>
        </div>
        <Badge tone={GRANT_STATUS_TONE[grant.status]}>
          {t(`common:enum.GrantStatus.${grant.status}`)}
        </Badge>
      </div>

      {grant.purpose ? (
        <p className="mt-3 text-sm text-ink-800">
          <span className="font-medium">{t('card.purpose')} :</span> {grant.purpose}
        </p>
      ) : null}

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div>
          <h4 className="text-sm font-semibold text-ink-700">{t('card.shared')}</h4>
          <ul className="mt-1 flex flex-col gap-1 text-sm text-ink-800">
            {grant.documents.map((d) => (
              <li key={`d${d.id}`}>
                {d.title}{' '}
                <span className="text-ink-600">
                  ({t(`common:enum.DocumentCategory.${d.category}`)})
                </span>
              </li>
            ))}
            {grant.preparations.map((p) => (
              <li key={`p${p.id}`}>
                {p.title} <span className="text-ink-600">({t('card.preparation')})</span>
              </li>
            ))}
            {grant.share_followup ? <li>{t('card.followup')}</li> : null}
            {grant.documents.length + grant.preparations.length === 0 && !grant.share_followup ? (
              <li className="text-ink-600">{t('summary.none')}</li>
            ) : null}
          </ul>
        </div>
        <div>
          <h4 className="text-sm font-semibold text-ink-700">{t('card.rights')}</h4>
          <ul className="mt-1 divide-y divide-ink-100 text-sm">
            <Flag on={grant.can_download} label={t('card.download')} />
            {isDoctor ? <Flag on={grant.can_add_careplan} label={t('card.careplan')} /> : null}
          </ul>
        </div>
      </div>

      <p className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-600">
        <span>
          {t('card.createdOn')} <DateText value={grant.created_at} format="date" />
        </span>
        {grant.status === 'revoked' ? (
          <span>
            {t('card.revokedOn')} <DateText value={grant.revoked_at} format="datetime" />
          </span>
        ) : grant.expires_at ? (
          <span>
            {t(grant.status === 'expired' ? 'card.expiredOn' : 'card.expiresOn')}{' '}
            <DateText value={grant.expires_at} format="datetime" />
          </span>
        ) : (
          <span>{t('card.noExpiry')}</span>
        )}
      </p>

      {active && (onEdit || onRevoke) ? (
        <div className="mt-4 flex flex-wrap justify-end gap-2 border-t border-ink-100 pt-3">
          {onEdit ? (
            <Button variant="secondary" size="sm" leftIcon={Pencil} onClick={() => onEdit(grant)}>
              {t('card.edit')}
            </Button>
          ) : null}
          {onRevoke ? (
            <Button variant="danger" size="sm" leftIcon={Ban} onClick={() => onRevoke(grant)}>
              {t('card.revoke')}
            </Button>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
