import { zodResolver } from '@hookform/resolvers/zod';
import { FileText, Pencil, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import {
  Alert,
  Button,
  Card,
  CardHeader,
  ConfirmDialog,
  FormField,
  ProvenanceBadge,
  Textarea,
  useToast,
} from '@/components/ui';
import { useExtractDocumentText, useUpdateDocument } from '@/services/api/documents';
import { toApiError } from '@/services/http';
import type { DocumentDetailOut } from '@/types/api';

const textSchema = z.object({ text: z.string().max(200_000, 'validation.textMax') });
type TextValues = z.infer<typeof textSchema>;

export interface DocumentTextCardProps {
  document: DocumentDetailOut;
  editing: boolean;
  onEditingChange: (editing: boolean) => void;
}

/** Extracted / manual text with its origin, OCR explanations and the manual-entry path. */
export function DocumentTextCard({ document, editing, onEditingChange }: DocumentTextCardProps) {
  const { t } = useTranslation('documents');
  const toast = useToast();
  const update = useUpdateDocument();
  const extract = useExtractDocumentText();
  const [pending, setPending] = useState<TextValues | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<TextValues>({
    resolver: zodResolver(textSchema),
    values: { text: document.text_content ?? '' },
  });

  const save = (values: TextValues) =>
    update.mutate(
      { id: document.id, input: { text_content: values.text.trim() ? values.text : null } },
      {
        onSuccess: () => {
          toast.success(t('text.saved'));
          setPending(null);
          onEditingChange(false);
        },
        onSettled: () => setPending(null),
      },
    );
  const onSubmit = handleSubmit((values) => {
    if (document.has_ai_summary) setPending(values);
    else save(values);
  });

  const source = document.text_source;
  const ocrProblem =
    document.ocr_status === 'unavailable' ||
    document.ocr_status === 'failed' ||
    document.ocr_status === 'no_text_found'
      ? document.ocr_status
      : null;
  const textOrigin = source === 'manual' ? 'patient' : source === 'none' ? null : 'document';

  return (
    <Card as="section" aria-labelledby="document-text-title">
      <CardHeader
        titleId="document-text-title"
        title={t('text.title')}
        icon={<FileText aria-hidden className="size-5 text-brand-700" />}
        actions={
          editing ? null : (
            <div className="flex flex-wrap gap-2">
              {source !== 'manual' ? (
                <Button
                  variant="ghost"
                  size="sm"
                  leftIcon={RefreshCw}
                  loading={extract.isPending}
                  onClick={() =>
                    extract.mutate(document.id, {
                      onSuccess: () => toast.success(t('text.reextracted')),
                    })
                  }
                >
                  {t('text.reextract')}
                </Button>
              ) : null}
              <Button
                variant="secondary"
                size="sm"
                leftIcon={Pencil}
                onClick={() => onEditingChange(true)}
              >
                {document.has_text ? t('text.edit') : t('text.enter')}
              </Button>
            </div>
          )
        }
      />

      <div className="mt-3 flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2 text-sm text-ink-700">
          {textOrigin ? <ProvenanceBadge origin={textOrigin} /> : null}
          <span>
            {t('text.source', { source: t(`common:enum.TextSource.${source}`) })}
            {source === 'manual' ? null : ` — ${t(`text.explain.${source}`)}`}
          </span>
        </div>
        {ocrProblem && source !== 'manual' ? (
          <Alert variant="info">{t(`text.ocr.${ocrProblem}`)}</Alert>
        ) : null}
        {extract.isError ? (
          <Alert variant="danger" live>
            {toApiError(extract.error).message}
          </Alert>
        ) : null}

        {editing ? (
          <form
            noValidate
            onSubmit={(event) => void onSubmit(event)}
            className="flex flex-col gap-3"
          >
            <FormField
              label={t('text.label')}
              hint={t('text.hint')}
              error={errors.text?.message ? t(errors.text.message) : null}
            >
              <Textarea rows={10} {...register('text')} />
            </FormField>
            {document.has_ai_summary ? (
              <Alert variant="warning">{t('text.summaryWarning')}</Alert>
            ) : null}
            {update.isError ? (
              <Alert variant="danger" live>
                {toApiError(update.error).message}
              </Alert>
            ) : null}
            <div className="flex flex-wrap justify-end gap-2">
              <Button
                variant="secondary"
                onClick={() => {
                  reset();
                  update.reset();
                  onEditingChange(false);
                }}
                disabled={update.isPending}
              >
                {t('common:actions.cancel')}
              </Button>
              <Button type="submit" loading={update.isPending}>
                {t('text.save')}
              </Button>
            </div>
          </form>
        ) : document.text_content ? (
          <pre className="max-h-96 overflow-auto rounded-lg border border-ink-200 bg-ink-50 p-3 font-sans text-sm whitespace-pre-wrap text-ink-900">
            {document.text_content}
          </pre>
        ) : (
          <p className="text-sm text-ink-600 italic">{t('text.empty')}</p>
        )}
      </div>

      <ConfirmDialog
        open={pending !== null}
        title={t('text.confirmTitle')}
        description={t('text.confirmDescription')}
        confirmLabel={t('text.confirmLabel')}
        loading={update.isPending}
        onConfirm={() => {
          if (pending) save(pending);
        }}
        onCancel={() => setPending(null)}
      />
    </Card>
  );
}
