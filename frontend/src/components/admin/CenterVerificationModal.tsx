import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import { orNull } from '@/components/care/careUtils';
import {
  Alert,
  applyApiFieldErrors,
  Button,
  FormField,
  Input,
  Modal,
  Select,
  Textarea,
  VerificationBadge,
  useToast,
} from '@/components/ui';
import { useSetCenterVerification } from '@/services/api/admin';
import { CENTER_VERIFICATIONS, type CenterOut } from '@/types/api';

const schema = z.object({
  verification_status: z.enum(CENTER_VERIFICATIONS),
  note: z.string().trim().max(500, 'validation.max500'),
  source: z
    .string()
    .trim()
    .max(300, 'validation.max300')
    .refine((v) => v === '' || v.length >= 3, 'validation.sourceMin'),
  source_url: z
    .string()
    .trim()
    .max(500, 'validation.max500')
    .refine((v) => v === '' || /^https?:\/\/\S+$/.test(v), 'validation.url'),
});
type Values = z.infer<typeof schema>;

/** Records a verification decision with its evidence (note, source, link). */
export function CenterVerificationModal({
  center,
  onClose,
}: {
  center: CenterOut;
  onClose: () => void;
}) {
  const { t } = useTranslation('admin');
  const toast = useToast();
  const mutation = useSetCenterVerification();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      verification_status: 'verified',
      note: '',
      source: '',
      source_url: '',
    },
  });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    mutation.mutate(
      {
        centerId: center.id,
        input: {
          verification_status: values.verification_status,
          note: orNull(values.note),
          source: orNull(values.source),
          source_url: orNull(values.source_url),
        },
      },
      {
        onSuccess: (saved) => {
          toast.success(
            t('verification.saved', {
              name: saved.name,
              status: t(`common:enum.CenterVerification.${saved.verification_status}`),
            }),
          );
          onClose();
        },
        onError: (error) => {
          if (
            !applyApiFieldErrors(error, setError, [
              'verification_status',
              'note',
              'source',
              'source_url',
            ])
          ) {
            setFormError(error.message);
          }
        },
      },
    );
  });

  return (
    <Modal
      open
      onClose={onClose}
      title={t('verification.title', { name: center.name })}
      description={t('verification.intro')}
      onSubmit={(event) => void onSubmit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('common:actions.cancel')}
          </Button>
          <Button type="submit" loading={mutation.isPending}>
            {t('verification.submit')}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <p className="flex flex-wrap items-center gap-2 text-sm text-ink-700">
          {t('verification.current')} :
          <VerificationBadge
            kind="center"
            status={center.verification_status}
            verifiedAt={center.verified_at}
          />
        </p>
        {formError ? (
          <Alert variant="danger" live>
            {formError}
          </Alert>
        ) : null}
        <FormField label={t('verification.status')} required>
          <Select
            {...register('verification_status')}
            options={CENTER_VERIFICATIONS.map((s) => ({
              value: s,
              label: t(`common:enum.CenterVerification.${s}`),
            }))}
          />
        </FormField>
        <FormField
          label={t('verification.note')}
          hint={t('verification.noteHint')}
          optional
          error={fe(errors.note?.message)}
        >
          <Textarea rows={3} {...register('note')} />
        </FormField>
        <FormField
          label={t('verification.source')}
          hint={t('verification.sourceHint')}
          optional
          error={fe(errors.source?.message)}
        >
          <Input autoComplete="off" {...register('source')} />
        </FormField>
        <FormField
          label={t('verification.sourceUrl')}
          optional
          error={fe(errors.source_url?.message)}
        >
          <Input type="url" autoComplete="off" {...register('source_url')} />
        </FormField>
      </div>
    </Modal>
  );
}
