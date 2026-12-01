import { zodResolver } from '@hookform/resolvers/zod';
import { ClipboardList, Pencil, Plus, Trash } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import {
  Alert,
  applyApiFieldErrors,
  Button,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  Modal,
  Select,
  Textarea,
  useToast,
} from '@/components/ui';
import {
  useCarePlans,
  useCreateCarePlan,
  useDeleteCarePlan,
  useUpdateCarePlan,
} from '@/services/api/care';
import { isApiError } from '@/services/http';
import { CARE_PLAN_STATUSES, type CarePlanOut, type CarePlanStatus } from '@/types/api';

import { CarePlanItem } from './CarePlanItem';
import { StatusSelect } from './StatusSelect';

export const carePlanSchema = z.object({
  title: z.string().trim().min(2, 'validation.titleMin').max(200, 'validation.max200'),
  instructions: z
    .string()
    .trim()
    .min(1, 'validation.instructionsRequired')
    .max(2000, 'validation.max2000'),
  follow_up_date: z.string(),
  status: z.enum(CARE_PLAN_STATUSES),
});
type Values = z.infer<typeof carePlanSchema>;
const FIELDS = ['title', 'instructions', 'follow_up_date', 'status'] as const;

function CarePlanForm({ plan, onClose }: { plan: CarePlanOut | null; onClose: () => void }) {
  const { t } = useTranslation('care');
  const toast = useToast();
  const create = useCreateCarePlan();
  const update = useUpdateCarePlan();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(carePlanSchema),
    defaultValues: {
      title: plan?.title ?? '',
      instructions: plan?.instructions ?? '',
      follow_up_date: plan?.follow_up_date ?? '',
      status: plan?.status ?? 'active',
    },
  });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    const input = { ...values, follow_up_date: values.follow_up_date || null };
    const handlers = {
      onSuccess: () => {
        toast.success(t(plan ? 'carePlans.updated' : 'carePlans.created'));
        onClose();
      },
      onError: (error: Error) => {
        if (!applyApiFieldErrors(error, setError, FIELDS)) setFormError(error.message);
      },
    };
    if (plan) update.mutate({ id: plan.id, input }, handlers);
    else create.mutate(input, handlers);
  });

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={t(plan ? 'carePlans.editTitle' : 'carePlans.createTitle')}
      description={t('carePlans.formIntro')}
      onSubmit={(event) => void onSubmit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('common:actions.cancel')}
          </Button>
          <Button type="submit" loading={create.isPending || update.isPending}>
            {t('common:actions.save')}
          </Button>
        </>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2">
        {formError ? (
          <Alert variant="danger" live className="sm:col-span-2">
            {formError}
          </Alert>
        ) : null}
        <FormField
          label={t('fields.title')}
          required
          error={fe(errors.title?.message)}
          className="sm:col-span-2"
        >
          <Input autoComplete="off" {...register('title')} />
        </FormField>
        <FormField
          label={t('fields.instructions')}
          required
          hint={t('carePlans.instructionsHint')}
          error={fe(errors.instructions?.message)}
          className="sm:col-span-2"
        >
          <Textarea rows={4} {...register('instructions')} />
        </FormField>
        <FormField label={t('carePlans.followUpDate')} optional>
          <Input type="date" {...register('follow_up_date')} />
        </FormField>
        <FormField label={t('fields.status')} required>
          <Select
            {...register('status')}
            options={CARE_PLAN_STATUSES.map((s) => ({
              value: s,
              label: t(`common:enum.CarePlanStatus.${s}`),
            }))}
          />
        </FormField>
      </div>
    </Modal>
  );
}

/**
 * Follow-up plan. Clinician instructions are read-only for the patient except their status;
 * the patient's own notes can be edited and deleted.
 */
export function CarePlansTab() {
  const { t } = useTranslation('care');
  const toast = useToast();
  const plans = useCarePlans();
  const update = useUpdateCarePlan();
  const remove = useDeleteCarePlan();
  const [editing, setEditing] = useState<CarePlanOut | 'new' | null>(null);
  const [deleting, setDeleting] = useState<CarePlanOut | null>(null);

  const sorted = useMemo(() => {
    const rank = (plan: CarePlanOut) => (plan.status === 'active' ? 0 : 1);
    return [...(plans.data ?? [])].sort(
      (a, b) =>
        rank(a) - rank(b) ||
        (a.follow_up_date ?? '9999').localeCompare(b.follow_up_date ?? '9999') ||
        b.created_at.localeCompare(a.created_at),
    );
  }, [plans.data]);

  const readonlyMessage = (error: Error) =>
    isApiError(error) && error.code === 'clinician_item_readonly'
      ? t('carePlans.readonlyError')
      : error.message;

  const changeStatus = (plan: CarePlanOut, status: CarePlanStatus) =>
    update.mutate(
      { id: plan.id, input: { status } },
      {
        onSuccess: () => toast.success(t('statusUpdated')),
        onError: (error) => toast.error(t('errors.statusFailed'), readonlyMessage(error)),
      },
    );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-2xl text-sm text-ink-600">{t('carePlans.intro')}</p>
        <Button leftIcon={Plus} onClick={() => setEditing('new')}>
          {t('carePlans.add')}
        </Button>
      </div>
      {plans.isPending ? (
        <LoadingState />
      ) : plans.isError ? (
        <ErrorState
          error={plans.error}
          onRetry={() => void plans.refetch()}
          retrying={plans.isFetching}
        />
      ) : sorted.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title={t('carePlans.empty')}
          description={t('carePlans.emptyHint')}
        />
      ) : (
        <ul className="flex flex-col gap-3" aria-label={t('carePlans.listLabel')}>
          {sorted.map((plan) => {
            const own = plan.author_role === 'patient';
            return (
              <li key={plan.id}>
                <CarePlanItem
                  plan={plan}
                  viewer="patient"
                  actions={
                    <>
                      <StatusSelect
                        enumName="CarePlanStatus"
                        values={CARE_PLAN_STATUSES}
                        value={plan.status}
                        disabled={update.isPending}
                        onChange={(status) => changeStatus(plan, status)}
                      />
                      {own ? (
                        <div className="ms-auto flex gap-2">
                          <Button
                            variant="secondary"
                            size="sm"
                            leftIcon={Pencil}
                            onClick={() => setEditing(plan)}
                          >
                            {t('common:actions.edit')}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            leftIcon={Trash}
                            onClick={() => setDeleting(plan)}
                          >
                            {t('common:actions.delete')}
                          </Button>
                        </div>
                      ) : (
                        <p className="w-full text-sm text-ink-600">
                          {t('carePlans.clinicianReadonly')}
                        </p>
                      )}
                    </>
                  }
                />
              </li>
            );
          })}
        </ul>
      )}
      {editing ? (
        <CarePlanForm plan={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />
      ) : null}
      <ConfirmDialog
        open={deleting !== null}
        title={t('carePlans.deleteTitle')}
        description={t('carePlans.deleteDescription')}
        confirmLabel={t('common:actions.delete')}
        loading={remove.isPending}
        onCancel={() => setDeleting(null)}
        onConfirm={() => {
          if (!deleting) return;
          remove.mutate(deleting.id, {
            onSuccess: () => {
              toast.success(t('carePlans.deleted'));
              setDeleting(null);
            },
            onError: (error) => {
              toast.error(t('errors.deleteFailed'), readonlyMessage(error));
              setDeleting(null);
            },
          });
        }}
      />
    </div>
  );
}
