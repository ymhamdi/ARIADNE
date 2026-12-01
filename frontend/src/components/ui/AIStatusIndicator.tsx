import {
  CircleCheck,
  LoaderCircle,
  TriangleExclamationPoint,
  Unplug,
  type LucideIcon,
} from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { useAIStatus } from '@/services/api/ai';

import { cn } from './cn';

type AIState = 'checking' | 'connected' | 'modelMissing' | 'unavailable';

const STATES: Record<AIState, { icon: LucideIcon; className: string }> = {
  checking: { icon: LoaderCircle, className: 'text-ink-500 motion-safe:animate-spin' },
  connected: { icon: CircleCheck, className: 'text-success' },
  modelMissing: { icon: TriangleExclamationPoint, className: 'text-warning' },
  unavailable: { icon: Unplug, className: 'text-danger' },
};

export interface AIStatusIndicatorProps {
  /** Icon + "IA" only (full label for screen readers and in the tooltip). */
  compact?: boolean;
  className?: string;
}

/**
 * Live state of the local AI (GET /api/ai/status, refreshed every minute):
 * "IA locale connectée" / "Modèle non installé" / "IA indisponible". Signed-in users only.
 */
export function AIStatusIndicator({ compact = false, className }: AIStatusIndicatorProps) {
  const { t } = useTranslation();
  const { data, isPending, isError } = useAIStatus();

  let state: AIState = 'connected';
  if (isPending) state = 'checking';
  else if (isError || !data || !data.ollama_reachable) state = 'unavailable';
  else if (!data.model_available) state = 'modelMissing';

  const label = t(`aiStatus.${state}`);
  const details = [label, data?.message, data ? t('aiStatus.model', { model: data.model }) : null]
    .filter(Boolean)
    .join(' — ');
  const { icon: Icon, className: iconClass } = STATES[state];

  return (
    <span
      role="status"
      title={details}
      data-state={state}
      className={cn(
        'inline-flex min-h-8 items-center gap-1.5 rounded-full border border-ink-200 bg-white px-2.5 text-xs font-medium text-ink-700',
        className,
      )}
    >
      <Icon aria-hidden className={cn('size-4 shrink-0', iconClass)} />
      {compact ? (
        <>
          <span aria-hidden>IA</span>
          <span className="sr-only">{label}</span>
        </>
      ) : (
        <span>{label}</span>
      )}
    </span>
  );
}
