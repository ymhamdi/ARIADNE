import { zodResolver } from '@hookform/resolvers/zod';
import { Bell, Check, Plus, RotateCcw, Trash, TriangleExclamationPoint } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import {
  Alert,
  applyApiFieldErrors,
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
  Switch,
  cn,
  useToast,
} from '@/components/ui';
import {
  useCreateReminder,
  useDeleteReminder,
  useReminders,
  useUpdateReminder,
} from '@/services/api/care';
import type { ReminderOut } from '@/types/api';

import { isReminderOverdue } from './careUtils';

const schema = z.object({
  title: z.string().trim().min(2, 'validation.titleMin').max(200, 'validation.max200'),
  remind_at: z.string().min(1, 'validation.dateRequired'),
});
type Values = z.infer<typeof schema>;

function ReminderForm() {
  const { t } = useTranslation('care');
  const toast = useToast();
  const create = useCreateReminder();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { title: '', remind_at: '' },
  });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    create.mutate(values, {
      onSuccess: () => {
        toast.success(t('reminders.created'));
        reset();
      },
      onError: (error) => {
        if (!applyApiFieldErrors(error, setError, ['title', 'remind_at'])) {
          setFormError(error.message);
        }
      },
    });
  });

  return (
    <Card as="section" aria-labelledby="reminder-form-title">
      <CardHeader titleId="reminder-form-title" titleAs="h3" title={t('reminders.formTitle')} />
      <form
        noValidate
        onSubmit={(event) => void onSubmit(event)}
        className="grid gap-4 sm:grid-cols-[1fr_auto_auto] sm:items-start"
      >
        {formError ? (
          <Alert variant="danger" live className="sm:col-span-3">
            {formError}
          </Alert>
        ) : null}
        <FormField label={t('fields.reminderTitle')} required error={fe(errors.title?.message)}>
          <Input
            autoComplete="off"
            placeholder={t('reminders.titlePlaceholder')}
            {...register('title')}
          />
        </FormField>
        <FormField label={t('fields.remind_at')} required error={fe(errors.remind_at?.message)}>
          <Input type="datetime-local" {...register('remind_at')} />
        </FormField>
        <Button type="submit" leftIcon={Plus} loading={create.isPending} className="sm:mt-7">
          {t('reminders.add')}
        </Button>
      </form>
    </Card>
  );
}

/** Reminders: create, mark done / not done, delete; overdue ones are highlighted. */
export function RemindersTab() {
  const { t } = useTranslation('care');
  const toast = useToast();
  const [includeDone, setIncludeDone] = useState(false);
  const reminders = useReminders({ include_done: includeDone });
  const update = useUpdateReminder();
  const remove = useDeleteReminder();
  const [deleting, setDeleting] = useState<ReminderOut | null>(null);

  const sorted = useMemo(
    () =>
      [...(reminders.data ?? [])].sort(
        (a, b) => Number(a.is_done) - Number(b.is_done) || a.remind_at.localeCompare(b.remind_at),
      ),
    [reminders.data],
  );
  const overdueCount = sorted.filter(isReminderOverdue).length;

  const toggleDone = (reminder: ReminderOut) =>
    update.mutate(
      { id: reminder.id, input: { is_done: !reminder.is_done } },
      {
        onSuccess: () =>
          toast.success(t(reminder.is_done ? 'reminders.reopened' : 'reminders.markedDone')),
        onError: (error) => toast.error(t('errors.statusFailed'), error.message),
      },
    );

  return (
    <div className="flex flex-col gap-5">
      <p className="max-w-2xl text-sm text-ink-600">{t('reminders.intro')}</p>
      <ReminderForm />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-lg font-semibold text-ink-900">{t('reminders.listTitle')}</h3>
        <Switch
          label={t('reminders.showDone')}
          checked={includeDone}
          onChange={(event) => setIncludeDone(event.target.checked)}
        />
      </div>
      {overdueCount > 0 ? (
        <Alert variant="warning" live>
          {t('reminders.overdueSummary', { count: overdueCount })}
        </Alert>
      ) : null}
      {reminders.isPending ? (
        <LoadingState />
      ) : reminders.isError ? (
        <ErrorState
          error={reminders.error}
          onRetry={() => void reminders.refetch()}
          retrying={reminders.isFetching}
        />
      ) : sorted.length === 0 ? (
        <EmptyState
          icon={Bell}
          title={t(includeDone ? 'reminders.emptyAll' : 'reminders.empty')}
          description={t('reminders.emptyHint')}
        />
      ) : (
        <ul className="flex flex-col gap-2" aria-label={t('reminders.listTitle')}>
          {sorted.map((reminder) => {
            const overdue = isReminderOverdue(reminder);
            return (
              <li
                key={reminder.id}
                className={cn(
                  'flex flex-wrap items-center gap-3 rounded-xl border bg-white p-4 shadow-card',
                  overdue ? 'border-warning border-s-4' : 'border-ink-200',
                  reminder.is_done && 'bg-ink-50',
                )}
              >
                <div className="min-w-0 flex-1">
                  <p
                    className={cn(
                      'font-semibold text-ink-900',
                      reminder.is_done && 'text-ink-600 line-through',
                    )}
                  >
                    {reminder.title}
                  </p>
                  <p className="text-sm text-ink-600">
                    <DateText value={reminder.remind_at} format="datetime" />
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {overdue ? (
                    <Badge tone="warning" icon={TriangleExclamationPoint}>
                      {t('reminders.overdue')}
                    </Badge>
                  ) : null}
                  {reminder.is_done ? <Badge tone="success">{t('reminders.done')}</Badge> : null}
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={reminder.is_done ? RotateCcw : Check}
                    disabled={update.isPending}
                    onClick={() => toggleDone(reminder)}
                    aria-label={t(
                      reminder.is_done ? 'reminders.reopenNamed' : 'reminders.markDoneNamed',
                      {
                        title: reminder.title,
                      },
                    )}
                  >
                    {t(reminder.is_done ? 'reminders.reopen' : 'reminders.markDone')}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    leftIcon={Trash}
                    onClick={() => setDeleting(reminder)}
                    aria-label={t('reminders.deleteNamed', { title: reminder.title })}
                  >
                    {t('common:actions.delete')}
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      <ConfirmDialog
        open={deleting !== null}
        title={t('reminders.deleteTitle')}
        description={t('reminders.deleteDescription', { title: deleting?.title ?? '' })}
        confirmLabel={t('common:actions.delete')}
        loading={remove.isPending}
        onCancel={() => setDeleting(null)}
        onConfirm={() => {
          if (!deleting) return;
          remove.mutate(deleting.id, {
            onSuccess: () => {
              toast.success(t('reminders.deleted'));
              setDeleting(null);
            },
            onError: (error) => {
              toast.error(t('errors.deleteFailed'), error.message);
              setDeleting(null);
            },
          });
        }}
      />
    </div>
  );
}
