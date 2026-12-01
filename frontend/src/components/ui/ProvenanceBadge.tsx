import {
  ClipboardCheck,
  FileText,
  Sparkles,
  Stethoscope,
  UserRound,
  type LucideIcon,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge, type BadgeTone } from './Badge';

/** Where a piece of information comes from (PrepOrigin ∪ RecordSource). */
export type ProvenanceOrigin = 'patient' | 'document' | 'consultation' | 'clinician' | 'ai';

/**
 * Provenance colours are a product feature and identical everywhere (ARCHITECTURE §9.2):
 * patient = brand teal, document = info blue, consultation / clinician = success green,
 * AI = violet with the "IA" label.
 */
export const PROVENANCE_STYLES: Record<ProvenanceOrigin, { tone: BadgeTone; icon: LucideIcon }> = {
  patient: { tone: 'brand', icon: UserRound },
  document: { tone: 'info', icon: FileText },
  consultation: { tone: 'success', icon: ClipboardCheck },
  clinician: { tone: 'success', icon: Stethoscope },
  ai: { tone: 'ai', icon: Sparkles },
};

export interface ProvenanceBadgeProps {
  origin: ProvenanceOrigin;
  /** Short label ("Patient", "Document", "IA"…) for dense lists. */
  compact?: boolean;
  /** Replaces the default label (keep the origin explicit, e.g. "Résumé généré par l'IA"). */
  label?: string;
  size?: 'sm' | 'md';
  className?: string;
}

/** Origin badge: icon + text (never colour only), with a description tooltip. */
export function ProvenanceBadge({
  origin,
  compact = false,
  label,
  size = 'sm',
  className,
}: ProvenanceBadgeProps) {
  const { t } = useTranslation();
  const style = PROVENANCE_STYLES[origin];
  const text = label ?? t(compact ? `provenance.${origin}.short` : `provenance.${origin}.label`);
  return (
    <Badge
      tone={style.tone}
      icon={style.icon}
      size={size}
      title={t(`provenance.${origin}.description`)}
      data-origin={origin}
      className={className}
    >
      <span className="sr-only">{t('provenance.srPrefix')} </span>
      {text}
    </Badge>
  );
}
