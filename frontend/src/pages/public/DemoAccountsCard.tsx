import { KeyRound, LogIn } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';

import { Badge, Button, Card, cn, SyntheticDataBadge } from '@/components/ui';
import type { Role } from '@/types/api';

/** Synthetic demo accounts created by the seed script (passwords are in the README only). */
export const DEMO_ACCOUNTS: readonly { role: Role; email: string }[] = [
  { role: 'patient', email: 'patient.demo@example.com' },
  { role: 'doctor', email: 'dr.demo@example.com' },
  { role: 'caregiver', email: 'aidant.demo@example.com' },
  { role: 'admin', email: 'admin.demo@example.com' },
];

/** True when the build sets VITE_SHOW_DEMO_ACCOUNTS=true. */
export function showDemoAccounts(): boolean {
  return import.meta.env.VITE_SHOW_DEMO_ACCOUNTS === 'true';
}

export interface DemoAccountsCardProps {
  /** Fills the login form; without it each account links to /login?email=… */
  onUse?: (email: string) => void;
  className?: string;
}

export function DemoAccountsCard({ onUse, className }: DemoAccountsCardProps) {
  const { t } = useTranslation();
  return (
    <Card tone="muted" padding="md" className={cn('border-dashed', className)}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink-900">{t('landing.demo.title')}</h2>
          <p className="mt-1 text-sm text-ink-600">{t('landing.demo.description')}</p>
        </div>
        <SyntheticDataBadge />
      </div>
      <ul className="mt-4 divide-y divide-ink-200 rounded-lg border border-ink-200 bg-white">
        {DEMO_ACCOUNTS.map((account) => {
          const role = t(`enum.Role.${account.role}`);
          return (
            <li
              key={account.email}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3"
            >
              <div className="min-w-0">
                <Badge tone="brand">{role}</Badge>
                <p className="mt-1 font-mono text-sm break-all text-ink-800">{account.email}</p>
              </div>
              {onUse ? (
                <Button
                  variant="secondary"
                  size="sm"
                  leftIcon={LogIn}
                  onClick={() => onUse(account.email)}
                  aria-label={t('landing.demo.useAccountFor', { role })}
                >
                  {t('landing.demo.useAccount')}
                </Button>
              ) : (
                <Link
                  to={`/login?email=${encodeURIComponent(account.email)}`}
                  aria-label={t('landing.demo.useAccountFor', { role })}
                  className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-brand-700 underline-offset-2 hover:underline"
                >
                  <LogIn aria-hidden className="size-4" />
                  {t('landing.demo.useAccount')}
                </Link>
              )}
            </li>
          );
        })}
      </ul>
      <p className="mt-3 flex items-center gap-2 text-sm text-ink-700">
        <KeyRound aria-hidden className="size-4 text-ink-500" />
        {t('landing.demo.password')}
      </p>
    </Card>
  );
}
