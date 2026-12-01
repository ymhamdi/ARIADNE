import { Power, PowerOff, UserCheck, Users } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router';

import { DoctorVerificationModal } from '@/components/admin/DoctorVerificationModal';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  ConfirmDialog,
  DateText,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  PageHeader,
  Pagination,
  Select,
  Table,
  VerificationBadge,
  useToast,
} from '@/components/ui';
import { useCurrentUser } from '@/contexts/AuthContext';
import { useAdminUsers, useUpdateAdminUser } from '@/services/api/admin';
import { ROLES, type Role, type UserOut } from '@/types/api';

import { useDebouncedValue } from '@/components/sharing/useDebouncedValue';

const PAGE_SIZE = 20;

function isRole(value: string | null): value is Role {
  return value !== null && (ROLES as readonly string[]).includes(value);
}

/** Doctors waiting for verification (role=doctor, filtered on the profile status). */
function PendingDoctors({ onReview }: { onReview: (user: UserOut) => void }) {
  const { t } = useTranslation('admin');
  const doctors = useAdminUsers({ role: 'doctor', limit: 200 });
  const pending = (doctors.data?.items ?? []).filter(
    (u) => u.doctor_profile?.verification_status === 'pending',
  );
  if (doctors.isPending) return <LoadingState />;
  if (doctors.isError) {
    return <ErrorState compact error={doctors.error} onRetry={() => void doctors.refetch()} />;
  }
  if (pending.length === 0) {
    return <EmptyState compact icon={UserCheck} title={t('users.noPending')} />;
  }
  return (
    <ul className="flex flex-col gap-2">
      {pending.map((doctor) => (
        <li
          key={doctor.id}
          className="flex flex-wrap items-center gap-3 rounded-lg border border-warning-100 bg-warning-50 p-3"
        >
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-ink-900">{doctor.full_name}</p>
            <p className="text-sm text-ink-700">
              {[doctor.doctor_profile?.specialty_name, doctor.email].filter(Boolean).join(' · ')}
            </p>
          </div>
          <Button size="sm" leftIcon={UserCheck} onClick={() => onReview(doctor)}>
            {t('users.review')}
          </Button>
        </li>
      ))}
    </ul>
  );
}

/** Accounts: filters, activation (with confirmation), doctor verification. */
export default function AdminUsersPage() {
  const { t } = useTranslation('admin');
  const toast = useToast();
  const me = useCurrentUser();
  const [searchParams] = useSearchParams();
  const initialRole = searchParams.get('role');
  const [role, setRole] = useState<Role | ''>(isRole(initialRole) ? initialRole : '');
  const [active, setActive] = useState<'' | 'true' | 'false'>('');
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const q = useDebouncedValue(query.trim());
  const filters = useMemo(
    () => ({
      role: role || undefined,
      q: q || undefined,
      is_active: active === '' ? undefined : active === 'true',
      limit: PAGE_SIZE,
      offset,
    }),
    [role, q, active, offset],
  );
  const users = useAdminUsers(filters);
  const update = useUpdateAdminUser();
  const [toggling, setToggling] = useState<UserOut | null>(null);
  const [reviewing, setReviewing] = useState<UserOut | null>(null);
  const showPending = searchParams.get('pending') === '1' || role === 'doctor' || role === '';

  const resetOffset =
    <T,>(setter: (value: T) => void) =>
    (value: T) => {
      setter(value);
      setOffset(0);
    };

  return (
    <>
      <PageHeader title={t('users.title')} description={t('users.intro')} />
      <div className="flex flex-col gap-6">
        {showPending ? (
          <Card as="section" aria-labelledby="pending-title">
            <CardHeader
              titleId="pending-title"
              title={t('users.pendingTitle')}
              description={t('users.pendingIntro')}
            />
            <PendingDoctors onReview={setReviewing} />
          </Card>
        ) : null}

        <section aria-labelledby="users-list-title" className="flex flex-col gap-4">
          <h2 id="users-list-title" className="text-xl font-semibold text-ink-900">
            {t('users.listTitle')}
          </h2>
          <div className="grid gap-3 sm:grid-cols-3">
            <FormField label={t('users.search')}>
              <Input
                type="search"
                value={query}
                onChange={(event) => resetOffset(setQuery)(event.target.value)}
              />
            </FormField>
            <FormField label={t('users.role')}>
              <Select
                value={role}
                onChange={(event) =>
                  resetOffset(setRole)(isRole(event.target.value) ? event.target.value : '')
                }
                options={[
                  { value: '', label: t('users.allRoles') },
                  ...ROLES.map((r) => ({ value: r, label: t(`common:enum.Role.${r}`) })),
                ]}
              />
            </FormField>
            <FormField label={t('users.state')}>
              <Select
                value={active}
                onChange={(event) => {
                  const value = event.target.value;
                  resetOffset(setActive)(value === 'true' || value === 'false' ? value : '');
                }}
                options={[
                  { value: '', label: t('users.allStates') },
                  { value: 'true', label: t('users.active') },
                  { value: 'false', label: t('users.inactive') },
                ]}
              />
            </FormField>
          </div>
          {users.isPending ? (
            <LoadingState />
          ) : users.isError ? (
            <ErrorState
              error={users.error}
              onRetry={() => void users.refetch()}
              retrying={users.isFetching}
            />
          ) : (
            <>
              <Table
                caption={t('users.listTitle')}
                rows={users.data.items}
                getRowKey={(u) => u.id}
                empty={<EmptyState icon={Users} title={t('users.empty')} />}
                columns={[
                  {
                    key: 'name',
                    header: t('users.col.name'),
                    primary: true,
                    cell: (u) => (
                      <span className="flex flex-col">
                        <span className="font-semibold text-ink-900">{u.full_name}</span>
                        <span className="text-sm break-all text-ink-600">{u.email}</span>
                      </span>
                    ),
                  },
                  {
                    key: 'role',
                    header: t('users.col.role'),
                    cell: (u) => (
                      <span className="flex flex-wrap gap-1.5">
                        <Badge tone="neutral">{t(`common:enum.Role.${u.role}`)}</Badge>
                        {u.doctor_profile ? (
                          <VerificationBadge
                            kind="doctor"
                            status={u.doctor_profile.verification_status}
                            verifiedAt={u.doctor_profile.verified_at}
                            size="sm"
                          />
                        ) : null}
                      </span>
                    ),
                  },
                  {
                    key: 'state',
                    header: t('users.col.state'),
                    cell: (u) => (
                      <Badge tone={u.is_active ? 'success' : 'danger'}>
                        {t(u.is_active ? 'users.active' : 'users.inactive')}
                      </Badge>
                    ),
                  },
                  {
                    key: 'created',
                    header: t('users.col.created'),
                    cell: (u) => <DateText value={u.created_at} format="date" />,
                  },
                  {
                    key: 'login',
                    header: t('users.col.lastLogin'),
                    cell: (u) => (
                      <DateText
                        value={u.last_login_at}
                        format="datetime"
                        fallback={t('users.never')}
                      />
                    ),
                  },
                  {
                    key: 'actions',
                    header: t('users.col.actions'),
                    mobileLabel: t('users.col.actions'),
                    cell: (u) =>
                      u.id === me.id ? (
                        <span className="text-sm text-ink-600">{t('users.self')}</span>
                      ) : (
                        <span className="flex flex-wrap gap-2">
                          {u.doctor_profile ? (
                            <Button
                              size="sm"
                              variant="secondary"
                              leftIcon={UserCheck}
                              onClick={() => setReviewing(u)}
                              aria-label={t('users.reviewNamed', { name: u.full_name })}
                            >
                              {t('users.review')}
                            </Button>
                          ) : null}
                          <Button
                            size="sm"
                            variant={u.is_active ? 'ghost' : 'secondary'}
                            leftIcon={u.is_active ? PowerOff : Power}
                            onClick={() => setToggling(u)}
                            aria-label={t(
                              u.is_active ? 'users.deactivateNamed' : 'users.activateNamed',
                              {
                                name: u.full_name,
                              },
                            )}
                          >
                            {t(u.is_active ? 'users.deactivate' : 'users.activate')}
                          </Button>
                        </span>
                      ),
                  },
                ]}
              />
              <Pagination
                total={users.data.total}
                limit={users.data.limit}
                offset={users.data.offset}
                onOffsetChange={setOffset}
              />
            </>
          )}
        </section>
      </div>

      {reviewing ? (
        <DoctorVerificationModal doctor={reviewing} onClose={() => setReviewing(null)} />
      ) : null}
      <ConfirmDialog
        open={toggling !== null}
        tone={toggling?.is_active ? 'danger' : 'primary'}
        title={t(toggling?.is_active ? 'users.deactivateTitle' : 'users.activateTitle', {
          name: toggling?.full_name ?? '',
        })}
        description={t(toggling?.is_active ? 'users.deactivateBody' : 'users.activateBody')}
        confirmLabel={t(toggling?.is_active ? 'users.deactivate' : 'users.activate')}
        loading={update.isPending}
        onCancel={() => setToggling(null)}
        onConfirm={() => {
          if (!toggling) return;
          const next = !toggling.is_active;
          update.mutate(
            { id: toggling.id, input: { is_active: next } },
            {
              onSuccess: (user) => {
                toast.success(
                  t(next ? 'users.activated' : 'users.deactivated', { name: user.full_name }),
                );
                setToggling(null);
              },
              onError: (error) => {
                toast.error(t('users.updateFailed'), error.message);
                setToggling(null);
              },
            },
          );
        }}
      />
    </>
  );
}
