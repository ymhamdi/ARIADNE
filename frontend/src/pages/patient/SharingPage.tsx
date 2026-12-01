import { Eye, Handshake, Plus, ShieldCheck, Timer } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';

import { AccessLog } from '@/components/sharing/AccessLog';
import { GrantCard } from '@/components/sharing/GrantCard';
import { GrantFormModal } from '@/components/sharing/GrantFormModal';
import {
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  FormField,
  LoadingState,
  PageHeader,
  Select,
  Tabs,
  useToast,
} from '@/components/ui';
import { useGrants, useRevokeGrant } from '@/services/api/sharing';
import { GRANT_STATUSES, type GrantOut, type GrantStatus } from '@/types/api';

function isGrantStatus(value: string): value is GrantStatus {
  return (GRANT_STATUSES as readonly string[]).includes(value);
}

function ConsentExplainer() {
  const { t } = useTranslation('sharing');
  const points = [
    { icon: Handshake, key: 'choose' },
    { icon: Timer, key: 'time' },
    { icon: Eye, key: 'trace' },
    { icon: ShieldCheck, key: 'revoke' },
  ] as const;
  return (
    <Card tone="brand" as="section" aria-labelledby="consent-title">
      <h2 id="consent-title" className="text-lg font-semibold text-brand-900">
        {t('consent.title')}
      </h2>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {points.map(({ icon: Icon, key }) => (
          <li key={key} className="flex gap-3 text-sm text-ink-800">
            <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-brand-700" />
            <span>{t(`consent.${key}`)}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function GrantsSection() {
  const { t } = useTranslation('sharing');
  const toast = useToast();
  const [status, setStatus] = useState<GrantStatus | ''>('');
  const grants = useGrants(status ? { status } : {});
  const revoke = useRevokeGrant();
  const [editing, setEditing] = useState<GrantOut | 'new' | null>(null);
  const [revoking, setRevoking] = useState<GrantOut | null>(null);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <FormField label={t('list.filter')} className="w-full sm:w-64">
          <Select
            value={status}
            onChange={(event) =>
              setStatus(isGrantStatus(event.target.value) ? event.target.value : '')
            }
            options={[
              { value: '', label: t('list.all') },
              ...GRANT_STATUSES.map((s) => ({
                value: s,
                label: t(`common:enum.GrantStatus.${s}`),
              })),
            ]}
          />
        </FormField>
        <Button leftIcon={Plus} onClick={() => setEditing('new')}>
          {t('newGrant')}
        </Button>
      </div>
      {grants.isPending ? (
        <LoadingState />
      ) : grants.isError ? (
        <ErrorState
          error={grants.error}
          onRetry={() => void grants.refetch()}
          retrying={grants.isFetching}
        />
      ) : grants.data.length === 0 ? (
        <EmptyState
          icon={Handshake}
          title={t(status ? 'list.emptyFiltered' : 'list.empty')}
          description={t('list.emptyHint')}
          action={
            status ? null : (
              <Button leftIcon={Plus} onClick={() => setEditing('new')}>
                {t('newGrant')}
              </Button>
            )
          }
        />
      ) : (
        <ul className="flex flex-col gap-3" aria-label={t('list.title')}>
          {grants.data.map((grant) => (
            <li key={grant.id}>
              <GrantCard grant={grant} onEdit={setEditing} onRevoke={setRevoking} />
            </li>
          ))}
        </ul>
      )}
      {editing ? (
        <GrantFormModal
          grant={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
        />
      ) : null}
      <ConfirmDialog
        open={revoking !== null}
        title={t('revoke.title', { name: revoking?.grantee.full_name ?? '' })}
        description={t('revoke.description', { name: revoking?.grantee.full_name ?? '' })}
        confirmLabel={t('revoke.confirm')}
        loading={revoke.isPending}
        onCancel={() => setRevoking(null)}
        onConfirm={() => {
          if (!revoking) return;
          revoke.mutate(revoking.id, {
            onSuccess: (grant) => {
              toast.success(t('revoke.done', { name: grant.grantee.full_name }));
              setRevoking(null);
            },
            onError: (error) => {
              toast.error(t('revoke.failed'), error.message);
              setRevoking(null);
            },
          });
        }}
      />
    </div>
  );
}

/** Patient consent management: grants, edit / revoke, access log. */
export default function SharingPage() {
  const { t } = useTranslation('sharing');
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = searchParams.get('tab') === 'log' ? 'log' : 'grants';
  return (
    <>
      <PageHeader title={t('title')} description={t('intro')} />
      <div className="flex flex-col gap-6">
        <ConsentExplainer />
        <Tabs
          label={t('tabsLabel')}
          value={tab}
          onValueChange={(id) => setSearchParams({ tab: id }, { replace: true })}
          items={[
            { id: 'grants', label: t('tabs.grants'), content: <GrantsSection /> },
            { id: 'log', label: t('tabs.log'), content: <AccessLog /> },
          ]}
        />
      </div>
    </>
  );
}
