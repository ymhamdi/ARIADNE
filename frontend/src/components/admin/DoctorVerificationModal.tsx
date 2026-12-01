import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import {
  Alert,
  Button,
  Fieldset,
  FormField,
  Modal,
  Textarea,
  VerificationBadge,
  cn,
  useToast,
} from '@/components/ui';
import { useSetDoctorVerification } from '@/services/api/admin';
import type { UserOut } from '@/types/api';

const schema = z.object({
  status: z.enum(['verified', 'rejected']),
  note: z.string().trim().max(500, 'validation.max500'),
});
type Values = z.infer<typeof schema>;

/** Verify or reject a doctor account (with an optional note kept in the audit trail). */
export function DoctorVerificationModal({
  doctor,
  onClose,
}: {
  doctor: UserOut;
  onClose: () => void;
}) {
  const { t } = useTranslation('admin');
  const toast = useToast();
  const mutation = useSetDoctorVerification();
  const [formError, setFormError] = useState<string | null>(null);
  const profile = doctor.doctor_profile;
  const {
    register,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { status: 'verified', note: '' },
  });
  const decision = watch('status');

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    mutation.mutate(
      { userId: doctor.id, input: { status: values.status, note: values.note || null } },
      {
        onSuccess: () => {
          toast.success(
            t(values.status === 'verified' ? 'doctor.verified' : 'doctor.rejected', {
              name: doctor.full_name,
            }),
          );
          onClose();
        },
        onError: (error) => setFormError(error.message),
      },
    );
  });

  const facts: [string, string | null][] = [
    [t('doctor.email'), doctor.email],
    [t('doctor.specialty'), profile?.specialty_name ?? null],
    [t('doctor.license'), profile?.license_number ?? null],
    [t('doctor.practice'), profile?.practice_center_name ?? null],
  ];

  return (
    <Modal
      open
      onClose={onClose}
      title={t('doctor.title', { name: doctor.full_name })}
      description={t('doctor.intro')}
      onSubmit={(event) => void onSubmit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('common:actions.cancel')}
          </Button>
          <Button
            type="submit"
            variant={decision === 'rejected' ? 'danger' : 'primary'}
            loading={mutation.isPending}
          >
            {t(decision === 'rejected' ? 'doctor.reject' : 'doctor.verify')}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        {formError ? (
          <Alert variant="danger" live>
            {formError}
          </Alert>
        ) : null}
        <dl className="grid gap-2 rounded-lg bg-ink-50 p-3 text-sm">
          {facts.map(([label, value]) => (
            <div key={label} className="flex flex-wrap gap-x-2">
              <dt className="font-medium text-ink-600">{label} :</dt>
              <dd className="text-ink-900">{value ?? t('common:ui.notAvailable')}</dd>
            </div>
          ))}
          {profile ? (
            <div className="flex flex-wrap items-center gap-x-2">
              <dt className="font-medium text-ink-600">{t('doctor.current')} :</dt>
              <dd>
                <VerificationBadge kind="doctor" status={profile.verification_status} />
              </dd>
            </div>
          ) : null}
        </dl>
        <Alert variant="info">{t('doctor.checkHint')}</Alert>
        <Fieldset legend={t('doctor.decision')} required>
          <div className="grid gap-2 sm:grid-cols-2">
            {(['verified', 'rejected'] as const).map((value) => (
              <label
                key={value}
                className={cn(
                  'flex min-h-11 cursor-pointer items-center gap-3 rounded-lg border p-3',
                  decision === value ? 'border-brand-600 bg-brand-50' : 'border-ink-200',
                )}
              >
                <input
                  type="radio"
                  value={value}
                  className="size-5 accent-brand-600"
                  {...register('status')}
                />
                <span className="font-medium text-ink-900">{t(`doctor.decisions.${value}`)}</span>
              </label>
            ))}
          </div>
        </Fieldset>
        <FormField
          label={t('doctor.note')}
          hint={t('doctor.noteHint')}
          optional
          error={errors.note?.message ? t(errors.note.message) : undefined}
        >
          <Textarea rows={3} {...register('note')} />
        </FormField>
      </div>
    </Modal>
  );
}
