import { zodResolver } from '@hookform/resolvers/zod';
import { FileText, Upload } from 'lucide-react';
import { useId, useState, type DragEvent } from 'react';
import { useController, useForm, type Control } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import {
  Alert,
  applyApiFieldErrors,
  Button,
  buttonClasses,
  cn,
  Fieldset,
  FormField,
  Input,
  Modal,
  Select,
  Textarea,
  useToast,
} from '@/components/ui';
import type { TransferProgress } from '@/services/api/common';
import { useUploadDocument } from '@/services/api/documents';
import { toApiError } from '@/services/http';
import { DOCUMENT_CATEGORIES, type DocumentCategory, type DocumentDetailOut } from '@/types/api';

import {
  checkDocumentFile,
  DOCUMENT_ACCEPT,
  formatFileSize,
  MAX_UPLOAD_MB,
  todayIso,
} from './documentFile';

const KNOWN_UPLOAD_ERRORS = ['file_too_large', 'unsupported_file_type', 'invalid_file'];

export const uploadSchema = z.object({
  file: z
    .custom<File>((value) => value instanceof File, 'validation.fileRequired')
    .superRefine((file, ctx) => {
      const problem = checkDocumentFile(file);
      if (problem) ctx.addIssue({ code: 'custom', message: `validation.${problem}` });
    }),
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
  manual_text: z.string().max(200_000, 'validation.textMax'),
});
type UploadInput = z.input<typeof uploadSchema>;
type UploadOutput = z.output<typeof uploadSchema>;

export interface DocumentUploadDialogProps {
  open: boolean;
  onClose: () => void;
  onUploaded: (document: DocumentDetailOut) => void;
}

export function DocumentUploadDialog({ open, onClose, onUploaded }: DocumentUploadDialogProps) {
  const { t } = useTranslation('documents');
  const toast = useToast();
  const [progress, setProgress] = useState<TransferProgress | null>(null);
  const upload = useUploadDocument({ onProgress: setProgress });
  const {
    register,
    handleSubmit,
    control,
    setError,
    reset,
    formState: { errors },
  } = useForm<UploadInput, unknown, UploadOutput>({
    resolver: zodResolver(uploadSchema),
    defaultValues: { title: '', category: '', document_date: '', notes: '', manual_text: '' },
  });
  const message = (key: string | undefined) => (key ? t(key, { max: MAX_UPLOAD_MB }) : null);

  const close = () => {
    if (upload.isPending) return;
    upload.reset();
    reset();
    setProgress(null);
    onClose();
  };

  const submit = handleSubmit((values) => {
    setProgress(null);
    upload.mutate(
      {
        file: values.file,
        title: values.title,
        category: values.category,
        document_date: values.document_date || null,
        notes: values.notes || null,
        manual_text: values.manual_text.trim() ? values.manual_text : null,
      },
      {
        onSuccess: (document) => {
          toast.success(t('upload.success'));
          reset();
          upload.reset();
          onUploaded(document);
        },
        onError: (error) => {
          applyApiFieldErrors(error, setError, ['title', 'category', 'document_date', 'notes']);
        },
      },
    );
  });

  const apiError = upload.isError ? toApiError(upload.error) : null;
  const percent = progress?.percent ?? null;

  return (
    <Modal
      open={open}
      onClose={close}
      title={t('upload.title')}
      description={t('upload.description', { max: MAX_UPLOAD_MB })}
      size="lg"
      closeOnBackdrop={!upload.isPending}
      closeOnEscape={!upload.isPending}
      onSubmit={(event) => void submit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={close} disabled={upload.isPending}>
            {t('common:actions.cancel')}
          </Button>
          <Button type="submit" leftIcon={Upload} loading={upload.isPending}>
            {t('upload.submit')}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-5">
        <FileDropField
          control={control}
          error={message(errors.file?.message)}
          disabled={upload.isPending}
        />
        <FormField label={t('upload.titleLabel')} required error={message(errors.title?.message)}>
          <Input
            placeholder={t('upload.titlePlaceholder')}
            maxLength={200}
            {...register('title')}
          />
        </FormField>
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <FormField
            label={t('upload.category')}
            required
            error={message(errors.category?.message)}
          >
            <Select
              placeholder={t('upload.categoryPlaceholder')}
              options={DOCUMENT_CATEGORIES.map((code) => ({
                value: code,
                label: t(`common:enum.DocumentCategory.${code}`),
              }))}
              {...register('category')}
            />
          </FormField>
          <FormField
            label={t('upload.date')}
            hint={t('upload.dateHint')}
            optional
            error={message(errors.document_date?.message)}
          >
            <Input type="date" max={todayIso()} {...register('document_date')} />
          </FormField>
        </div>
        <FormField label={t('upload.notes')} optional error={message(errors.notes?.message)}>
          <Textarea rows={2} maxLength={2000} {...register('notes')} />
        </FormField>
        <FormField
          label={t('upload.manualText')}
          hint={t('upload.manualTextHint')}
          optional
          error={message(errors.manual_text?.message)}
        >
          <Textarea rows={4} {...register('manual_text')} />
        </FormField>

        <p className="text-xs text-ink-600">{t('upload.serverChecks')}</p>

        {upload.isPending ? (
          <div className="flex flex-col gap-1.5">
            <p className="text-sm font-medium text-ink-700" aria-live="polite">
              {percent === null ? t('upload.uploadingUnknown') : t('upload.uploading', { percent })}
            </p>
            <div
              role="progressbar"
              aria-label={t('upload.progressLabel')}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent ?? undefined}
              className="h-2 overflow-hidden rounded-full bg-ink-100"
            >
              <div
                className={cn(
                  'h-full rounded-full bg-brand-600 transition-[width] duration-200',
                  percent === null && 'w-full motion-safe:animate-pulse',
                )}
                style={percent === null ? undefined : { width: `${percent}%` }}
              />
            </div>
          </div>
        ) : null}

        {apiError ? (
          <Alert variant="danger" live title={t('upload.errorTitle')}>
            <p>{apiError.message}</p>
            {KNOWN_UPLOAD_ERRORS.includes(apiError.code) ? (
              <p className="mt-1">{t(`upload.errors.${apiError.code}`)}</p>
            ) : null}
          </Alert>
        ) : null}
      </div>
    </Modal>
  );
}

/** File picker + drag & drop zone; the real <input type="file"> stays keyboard-focusable. */
function FileDropField({
  control,
  error,
  disabled,
}: {
  control: Control<UploadInput, unknown, UploadOutput>;
  error: string | null;
  disabled: boolean;
}) {
  const { t, i18n } = useTranslation('documents');
  const inputId = useId();
  const [dragging, setDragging] = useState(false);
  const { field } = useController({ control, name: 'file' });
  const file = field.value instanceof File ? field.value : null;

  const choose = (next: File | undefined) => {
    if (!next) return;
    field.onChange(next);
    field.onBlur();
  };
  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    if (!disabled) choose(event.dataTransfer.files[0]);
  };
  const pickerLabelClass = cn(
    buttonClasses({ variant: 'secondary', size: 'md' }),
    'cursor-pointer peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-brand-600',
  );
  const input = (
    <input
      id={inputId}
      ref={field.ref}
      name={field.name}
      type="file"
      accept={DOCUMENT_ACCEPT}
      disabled={disabled}
      className="peer sr-only"
      aria-invalid={error ? true : undefined}
      onChange={(event) => {
        choose(event.target.files?.[0]);
        event.target.value = '';
      }}
    />
  );

  return (
    <Fieldset legend={t('upload.file')} error={error}>
      <div
        onDragOver={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        data-dragging={dragging || undefined}
        className={cn(
          'rounded-xl border-2 border-dashed p-4 transition-colors sm:p-5',
          dragging
            ? 'border-brand-600 bg-brand-50'
            : error
              ? 'border-danger bg-danger-50'
              : 'border-ink-300 bg-ink-50',
        )}
      >
        {file ? (
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div className="flex min-w-0 flex-1 items-center gap-3">
              <FileText aria-hidden className="size-8 shrink-0 text-brand-700" />
              <div className="min-w-0">
                <p className="truncate font-medium text-ink-900">{file.name}</p>
                <p className="text-sm text-ink-600">{formatFileSize(file.size, i18n.language)}</p>
              </div>
            </div>
            <div className="flex">
              {input}
              <label htmlFor={inputId} className={pickerLabelClass}>
                {t('upload.change')}
              </label>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2 text-center">
            <Upload aria-hidden className="size-8 text-brand-700" />
            <p className="font-medium text-ink-900">{t('upload.dropTitle')}</p>
            <p className="text-sm text-ink-600">{t('upload.dropOr')}</p>
            <div className="flex">
              {input}
              <label htmlFor={inputId} className={pickerLabelClass}>
                {t('upload.browse')}
              </label>
            </div>
            <p className="text-xs text-ink-600">{t('upload.dropHint', { max: MAX_UPLOAD_MB })}</p>
          </div>
        )}
      </div>
    </Fieldset>
  );
}
