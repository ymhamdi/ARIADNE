import { FlaskConical } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge } from './Badge';

export interface SyntheticDataBadgeProps {
  /** "short" shows "Démo" (map markers, tight spaces). */
  variant?: 'full' | 'short';
  size?: 'sm' | 'md';
  className?: string;
}

/** Amber dashed "Données fictives" badge for synthetic / demo records. */
export function SyntheticDataBadge({
  variant = 'full',
  size = 'sm',
  className,
}: SyntheticDataBadgeProps) {
  const { t } = useTranslation();
  return (
    <Badge
      tone="synthetic"
      icon={FlaskConical}
      size={size}
      title={t('synthetic.description')}
      className={className}
    >
      {variant === 'short' ? t('synthetic.short') : t('synthetic.label')}
    </Badge>
  );
}
