import { BadgeCheck, BadgeX, CircleDashed, Hourglass, type LucideIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import type { CenterVerification, DoctorVerification } from '@/types/api';

import { Badge, type BadgeTone } from './Badge';
import { formatDate } from './dateFormat';
import { SyntheticDataBadge } from './SyntheticDataBadge';

type Style = { tone: BadgeTone; icon: LucideIcon };

const CENTER: Record<Exclude<CenterVerification, 'synthetic_demo'>, Style> = {
  unverified: { tone: 'neutral', icon: CircleDashed },
  verified: { tone: 'success', icon: BadgeCheck },
  rejected: { tone: 'danger', icon: BadgeX },
};

const DOCTOR: Record<DoctorVerification, Style> = {
  pending: { tone: 'warning', icon: Hourglass },
  verified: { tone: 'success', icon: BadgeCheck },
  rejected: { tone: 'danger', icon: BadgeX },
};

export type VerificationBadgeProps = {
  size?: 'sm' | 'md';
  /** Adds "Vérifié le …" to the tooltip. */
  verifiedAt?: string | null;
  className?: string;
} & (
  { kind: 'center'; status: CenterVerification } | { kind: 'doctor'; status: DoctorVerification }
);

/** Verification status of a directory centre or of a doctor account. */
export function VerificationBadge(props: VerificationBadgeProps) {
  const { t, i18n } = useTranslation();
  const { size = 'sm', verifiedAt, className } = props;
  if (props.kind === 'center' && props.status === 'synthetic_demo') {
    return <SyntheticDataBadge size={size} className={className} />;
  }
  const style =
    props.kind === 'center'
      ? CENTER[props.status as Exclude<CenterVerification, 'synthetic_demo'>]
      : DOCTOR[props.status];
  const description = t(`verification.${props.kind}Description.${props.status}`);
  const date = verifiedAt ? formatDate(verifiedAt, 'date', i18n.language) : '';
  return (
    <Badge
      tone={style.tone}
      icon={style.icon}
      size={size}
      title={date ? `${description} ${t('verification.verifiedOn', { date })}` : description}
      className={className}
    >
      {t(`verification.${props.kind}.${props.status}`)}
    </Badge>
  );
}
