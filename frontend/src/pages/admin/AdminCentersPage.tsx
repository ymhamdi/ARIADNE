import {
  BadgeCheck,
  Hospital,
  ListChecks,
  Pencil,
  Plus,
  Power,
  PowerOff,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { CenterFormModal, centerToReplace } from '@/components/admin/CenterFormModal';
import { CenterVerificationModal } from '@/components/admin/CenterVerificationModal';
import { ServicesModal } from '@/components/admin/ServicesModal';
import { useDebouncedValue } from '@/components/sharing/useDebouncedValue';
import {
  Badge,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  PageHeader,
  Pagination,
  Select,
  Switch,
  Table,
  VerificationBadge,
  useToast,
} from '@/components/ui';
import { useAdminCenters, useDeleteCenter, useUpdateCenter } from '@/services/api/admin';
import { useGovernorates } from '@/services/api/directory';
import {
  CENTER_TYPES,
  CENTER_VERIFICATIONS,
  type CenterOut,
  type CenterType,
  type CenterVerification,
} from '@/types/api';

const PAGE_SIZE = 20;

function oneOf<T extends string>(values: readonly T[], value: string): T | undefined {
  return (values as readonly string[]).includes(value) ? (value as T) : undefined;
}

/** Healthcare directory management: centres, services, verification, (de)activation. */
export default function AdminCentersPage() {
  const { t } = useTranslation('admin');
  const toast = useToast();
  const governorates = useGovernorates({ staleTime: 60 * 60 * 1000 });
  const [query, setQuery] = useState('');
  const [governorate, setGovernorate] = useState('');
  const [verification, setVerification] = useState<CenterVerification | ''>('');
  const [centerType, setCenterType] = useState<CenterType | ''>('');
  const [includeInactive, setIncludeInactive] = useState(true);
  const [offset, setOffset] = useState(0);
  const q = useDebouncedValue(query.trim());
  const filters = useMemo(
    () => ({
      q: q || undefined,
      governorate: governorate || undefined,
      verification: verification || undefined,
      center_type: centerType || undefined,
      include_inactive: includeInactive,
      limit: PAGE_SIZE,
      offset,
    }),
    [q, governorate, verification, centerType, includeInactive, offset],
  );
  const centers = useAdminCenters(filters);
  const update = useUpdateCenter();
  const remove = useDeleteCenter();
  const [editing, setEditing] = useState<CenterOut | 'new' | null>(null);
  const [servicesId, setServicesId] = useState<number | null>(null);
  const [verifying, setVerifying] = useState<CenterOut | null>(null);
  const [deactivating, setDeactivating] = useState<CenterOut | null>(null);
  // Read the centre from the live list so the services dialog reflects every change.
  const servicesCenter = centers.data?.items.find((c) => c.id === servicesId) ?? null;

  const filter =
    <T,>(setter: (value: T) => void) =>
    (value: T) => {
      setter(value);
      setOffset(0);
    };

  const reactivate = (center: CenterOut) =>
    update.mutate(
      { id: center.id, input: centerToReplace(center, { is_active: true }) },
      {
        onSuccess: () => toast.success(t('centers.reactivated', { name: center.name })),
        onError: (error) => toast.error(t('centers.failed'), error.message),
      },
    );

  return (
    <>
      <PageHeader
        title={t('centers.title')}
        description={t('centers.intro')}
        actions={
          <Button leftIcon={Plus} onClick={() => setEditing('new')}>
            {t('centers.add')}
          </Button>
        }
      />
      <div className="flex flex-col gap-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <FormField label={t('centers.search')}>
            <Input
              type="search"
              value={query}
              onChange={(event) => filter(setQuery)(event.target.value)}
            />
          </FormField>
          <FormField label={t('centers.fields.governorate')}>
            <Select
              value={governorate}
              onChange={(event) => filter(setGovernorate)(event.target.value)}
              options={[
                { value: '', label: t('centers.allGovernorates') },
                ...(governorates.data ?? []).map((g) => ({ value: g.name, label: g.name })),
              ]}
            />
          </FormField>
          <FormField label={t('centers.fields.center_type')}>
            <Select
              value={centerType}
              onChange={(event) =>
                filter(setCenterType)(oneOf(CENTER_TYPES, event.target.value) ?? '')
              }
              options={[
                { value: '', label: t('centers.allTypes') },
                ...CENTER_TYPES.map((type) => ({
                  value: type,
                  label: t(`common:enum.CenterType.${type}`),
                })),
              ]}
            />
          </FormField>
          <FormField label={t('centers.fields.verification_status')}>
            <Select
              value={verification}
              onChange={(event) =>
                filter(setVerification)(oneOf(CENTER_VERIFICATIONS, event.target.value) ?? '')
              }
              options={[
                { value: '', label: t('centers.allStatuses') },
                ...CENTER_VERIFICATIONS.map((s) => ({
                  value: s,
                  label: t(`common:enum.CenterVerification.${s}`),
                })),
              ]}
            />
          </FormField>
        </div>
        <Switch
          label={t('centers.includeInactive')}
          checked={includeInactive}
          onChange={(event) => filter(setIncludeInactive)(event.target.checked)}
        />
        {centers.isPending ? (
          <LoadingState />
        ) : centers.isError ? (
          <ErrorState
            error={centers.error}
            onRetry={() => void centers.refetch()}
            retrying={centers.isFetching}
          />
        ) : (
          <>
            <Table
              caption={t('centers.title')}
              rows={centers.data.items}
              getRowKey={(c) => c.id}
              empty={<EmptyState icon={Hospital} title={t('centers.empty')} />}
              columns={[
                {
                  key: 'name',
                  header: t('centers.col.name'),
                  primary: true,
                  cell: (c) => (
                    <span className="flex flex-col">
                      <span className="font-semibold text-ink-900">{c.name}</span>
                      <span className="text-sm text-ink-600">
                        {c.city}, {c.governorate} · {t(`common:enum.CenterType.${c.center_type}`)}
                      </span>
                    </span>
                  ),
                },
                {
                  key: 'verification',
                  header: t('centers.col.verification'),
                  cell: (c) => (
                    <VerificationBadge
                      kind="center"
                      status={c.verification_status}
                      verifiedAt={c.verified_at}
                      size="sm"
                    />
                  ),
                },
                {
                  key: 'services',
                  header: t('centers.col.services'),
                  cell: (c) =>
                    t('centers.servicesCount', {
                      active: c.services.filter((s) => s.is_active).length,
                      total: c.services.length,
                    }),
                },
                {
                  key: 'state',
                  header: t('centers.col.state'),
                  cell: (c) => (
                    <Badge tone={c.is_active ? 'success' : 'neutral'}>
                      {t(c.is_active ? 'centers.active' : 'centers.inactive')}
                    </Badge>
                  ),
                },
                {
                  key: 'actions',
                  header: t('centers.col.actions'),
                  mobileLabel: t('centers.col.actions'),
                  cell: (c) => (
                    <span className="flex flex-wrap gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={Pencil}
                        onClick={() => setEditing(c)}
                        aria-label={t('centers.editNamed', { name: c.name })}
                      >
                        {t('common:actions.edit')}
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={ListChecks}
                        onClick={() => setServicesId(c.id)}
                        aria-label={t('centers.servicesNamed', { name: c.name })}
                      >
                        {t('centers.services')}
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        leftIcon={BadgeCheck}
                        onClick={() => setVerifying(c)}
                        aria-label={t('centers.verifyNamed', { name: c.name })}
                      >
                        {t('centers.verify')}
                      </Button>
                      {c.is_active ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          leftIcon={PowerOff}
                          onClick={() => setDeactivating(c)}
                          aria-label={t('centers.deactivateNamed', { name: c.name })}
                        >
                          {t('centers.deactivate')}
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          variant="ghost"
                          leftIcon={Power}
                          disabled={update.isPending}
                          onClick={() => reactivate(c)}
                          aria-label={t('centers.reactivateNamed', { name: c.name })}
                        >
                          {t('centers.reactivate')}
                        </Button>
                      )}
                    </span>
                  ),
                },
              ]}
            />
            <Pagination
              total={centers.data.total}
              limit={centers.data.limit}
              offset={centers.data.offset}
              onOffsetChange={setOffset}
            />
          </>
        )}
      </div>

      {editing ? (
        <CenterFormModal
          center={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
        />
      ) : null}
      {servicesCenter ? (
        <ServicesModal center={servicesCenter} onClose={() => setServicesId(null)} />
      ) : null}
      {verifying ? (
        <CenterVerificationModal center={verifying} onClose={() => setVerifying(null)} />
      ) : null}
      <ConfirmDialog
        open={deactivating !== null}
        title={t('centers.deactivateTitle', { name: deactivating?.name ?? '' })}
        description={t('centers.deactivateBody')}
        confirmLabel={t('centers.deactivate')}
        loading={remove.isPending}
        onCancel={() => setDeactivating(null)}
        onConfirm={() => {
          if (!deactivating) return;
          remove.mutate(deactivating.id, {
            onSuccess: () => {
              toast.success(t('centers.deactivated', { name: deactivating.name }));
              setDeactivating(null);
            },
            onError: (error) => {
              toast.error(t('centers.failed'), error.message);
              setDeactivating(null);
            },
          });
        }}
      />
    </>
  );
}
