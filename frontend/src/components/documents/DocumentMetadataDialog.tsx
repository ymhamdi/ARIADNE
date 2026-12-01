import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import {
  Alert,
  applyApiFieldErrors,
  Button,
  FormField,
  Input,
  Modal,
  Select,
  Textarea,
  useToast,
} from '@/components/ui';
import { useUpdateDocument } from '@/services/api/documents';
import { toApiError } from '@/services/http';
import { DOCUMENT_CATEGORIES, type DocumentCategory, type DocumentDetailOut } from '@/types/api';

import { todayIso } from './documentFile';

const schema = z.object({
  title: z.string().trim().min(2, 'validation.titleMin').max(200, 'validation.titleMax'),
  category: z
    .string()
    .refine(
      (value) => (DOCUMENT_CATEGORIES as readonly string[]).includes(value),
      'validation.categoryRequired',
    )
    .transform((value) => value as DocumentCategory),
  document_date: z
    .string()
    .refine((value) => value === '' || value <= todayIso(), 'validation.dateFuture'),
  notes: z.string().trim().max(2000, 'validation.notesMax'),
});
type MetadataInput = z.input<typeof schema>;
type MetadataOutput = z.output<typeof schema>;

export interface DocumentMetadataDialogProps {
  document: DocumentDetailOut;
  open: boolean;
  onClose: () => void;
}

/** Edits title, category, date and notes (the text is edited in its own card). */
export function DocumentMetadataDialog({ document, open, onClose }: DocumentMetadataDialogProps) {
  const { t } = useTranslation('documents');
  const toast = useToast();
  const update = useUpdateDocument();
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<MetadataInput, unknown, MetadataOutput>({
    resolver: zodResolver(schema),
    values: {
      title: document.title,
      category: document.category,
      document_date: document.document_date ?? '',
      notes: document.notes ?? '',
    },
  });
  const message = (key: string | undefined) => (key ? t(key) : null);

  const close = () => {
    reset();
    update.reset();
    onClose();
  };
  const submit = handleSubmit((values) =>
    update.mutate(
      {
        id: document.id,
        input: {
          title: values.title,
          category: values.category,
          document_date: values.document_date || null,
          notes: values.notes || null,
        },
      },
      {
        onSuccess: () => {
          toast.success(t('detail.saved'));
          update.reset();
          onClose();
        },
        onError: (error) =>
          applyApiFieldErrors(error, setError, ['title', 'category', 'document_date', 'notes']),
      },
    ),
  );

  return (
    <Modal
      open={open}
      onClose={close}
      title={t('detail.editTitle')}
      onSubmit={(event) => void submit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={close} disabled={update.isPending}>
            {t('common:actions.cancel')}
          </Button>
          <Button type="submit" loading={update.isPending}>
            {t('common:actions.save')}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-5">
        <FormField label={t('upload.titleLabel')} required error={message(errors.title?.message)}>
          <Input maxLength={200} {...register('title')} />
        </FormField>
        <FormField label={t('upload.category')} required error={message(errors.category?.message)}>
          <Select
            options={DOCUMENT_CATEGORIES.map((code) => ({
              value: code,
              label: t(`common:enum.DocumentCategory.${code}`),
            }))}
            {...register('category')}
          />
        </FormField>
        <FormField label={t('upload.date')} optional error={message(errors.document_date?.message)}>
          <Input type="date" max={todayIso()} {...register('document_date')} />
        </FormField>
        <FormField label={t('upload.notes')} optional error={message(errors.notes?.message)}>
          <Textarea rows={3} maxLength={2000} {...register('notes')} />
        </FormField>
        {update.isError ? (
          <Alert variant="danger" live>
            {toApiError(update.error).message}
          </Alert>
        ) : null}
      </div>
    </Modal>
  );
}
