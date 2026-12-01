import { zodResolver } from '@hookform/resolvers/zod';
import { Stethoscope } from 'lucide-react';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import { todayInTunis } from '@/components/care/careUtils';
import {
  Alert,
  applyApiFieldErrors,
  Button,
  FormField,
  Input,
  Modal,
  Textarea,
  useToast,
} from '@/components/ui';
import { useCurrentUser } from '@/contexts/AuthContext';
import { useCreateSharedCarePlan } from '@/services/api/shared';
import { isApiError } from '@/services/http';

const schema = z.object({
  title: z.string().trim().min(2, 'validation.titleMin').max(200, 'validation.max200'),
  instructions: z
    .string()
    .trim()
    .min(1, 'validation.instructionsRequired')
    .max(2000, 'validation.max2000'),
  follow_up_date: z.string(),
});
type Values = z.infer<typeof schema>;

export interface AddCarePlanModalProps {
  patientId: number;
  patientName: string;
  onClose: () => void;
}

/** A verified doctor allowed by the grant writes a follow-up instruction (never the AI). */
export function AddCarePlanModal({ patientId, patientName, onClose }: AddCarePlanModalProps) {
  const { t } = useTranslation('shared');
  const toast = useToast();
  const me = useCurrentUser();
  const create = useCreateSharedCarePlan();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { title: '', instructions: '', follow_up_date: '' },
  });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    create.mutate(
      {
        patientId,
        input: { ...values, follow_up_date: values.follow_up_date || null },
      },
      {
        onSuccess: () => {
          toast.success(t('careplan.created', { name: patientName }));
          onClose();
        },
        onError: (error) => {
          if (isApiError(error) && error.code === 'careplan_not_permitted') {
            setFormError(t('careplan.notPermitted'));
            return;
          }
          if (!applyApiFieldErrors(error, setError, ['title', 'instructions', 'follow_up_date'])) {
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
      size="lg"
      title={t('careplan.title')}
      description={t('careplan.intro', { name: patientName })}
      onSubmit={(event) => void onSubmit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('common:actions.cancel')}
          </Button>
          <Button type="submit" leftIcon={Stethoscope} loading={create.isPending}>
            {t('careplan.submit')}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <Alert variant="info">{t('careplan.authorship', { name: me.full_name })}</Alert>
        {formError ? (
          <Alert variant="danger" live>
            {formError}
          </Alert>
        ) : null}
        <FormField label={t('careplan.fields.title')} required error={fe(errors.title?.message)}>
          <Input autoComplete="off" {...register('title')} />
        </FormField>
        <FormField
          label={t('careplan.fields.instructions')}
          required
          hint={t('careplan.fields.instructionsHint')}
          error={fe(errors.instructions?.message)}
        >
          <Textarea rows={5} {...register('instructions')} />
        </FormField>
        <FormField
          label={t('careplan.fields.followUpDate')}
          optional
          error={fe(errors.follow_up_date?.message)}
          className="sm:max-w-xs"
        >
          <Input type="date" min={todayInTunis()} {...register('follow_up_date')} />
        </FormField>
      </div>
    </Modal>
  );
}
