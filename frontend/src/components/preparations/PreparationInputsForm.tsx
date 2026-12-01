import { zodResolver } from '@hookform/resolvers/zod';
import { ListChecks, Plus, Save, Sparkles, Trash } from 'lucide-react';
import type { ReactNode } from 'react';
import {
  useController,
  useFieldArray,
  useForm,
  type Control,
  type FieldPath,
} from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import { todayIso } from '@/components/documents/documentFile';
import {
  Button,
  Card,
  Checkbox,
  Fieldset,
  formatDate,
  FormField,
  IconButton,
  Input,
  Skeleton,
  Textarea,
} from '@/components/ui';
import { useConsultations } from '@/services/api/care';
import { useDocuments } from '@/services/api/documents';
import type { PreparationInputs, PreparationOut } from '@/types/api';

const MAX_LIST = 15;
const MAX_SELECTION = 10;

const shortText = z.string().trim().min(2, 'validation.textMin').max(300, 'validation.textMax');
const schema = z.object({
  title: z.string().trim().min(2, 'validation.titleMin').max(200, 'validation.titleMax'),
  reason: z.string().trim().max(500, 'validation.reasonMax'),
  symptoms: z
    .array(
      z.object({
        text: shortText,
        started_on: z
          .string()
          .refine((value) => value === '' || value <= todayIso(), 'validation.dateFuture'),
        notes: z.string().trim().max(500, 'validation.notesMax'),
      }),
    )
    .max(MAX_LIST, 'validation.maxItems'),
  questions: z.array(z.object({ value: shortText })).max(MAX_LIST, 'validation.maxItems'),
  info_to_share: z.array(z.object({ value: shortText })).max(MAX_LIST, 'validation.maxItems'),
  document_ids: z.array(z.number()).max(MAX_SELECTION, 'validation.maxSelection'),
  consultation_ids: z.array(z.number()).max(MAX_SELECTION, 'validation.maxSelection'),
});
export type InputsFormValues = z.input<typeof schema>;
type InputsFormOutput = z.output<typeof schema>;

export type InputsIntent = 'save' | 'generate' | 'manual';

export interface InputsSubmission {
  title: string;
  inputs: PreparationInputs;
}

export function toFormValues(preparation?: PreparationOut): InputsFormValues {
  const inputs = preparation?.inputs;
  return {
    title: preparation?.title ?? '',
    reason: inputs?.reason ?? '',
    symptoms: (inputs?.symptoms ?? []).map((symptom) => ({
      text: symptom.text,
      started_on: symptom.started_on ?? '',
      notes: symptom.notes ?? '',
    })),
    questions: (inputs?.questions ?? []).map((value) => ({ value })),
    info_to_share: (inputs?.info_to_share ?? []).map((value) => ({ value })),
    document_ids: inputs?.document_ids ?? [],
    consultation_ids: inputs?.consultation_ids ?? [],
  };
}

function toSubmission(values: InputsFormOutput): InputsSubmission {
  return {
    title: values.title,
    inputs: {
      reason: values.reason || null,
      symptoms: values.symptoms.map((symptom) => ({
        text: symptom.text,
        started_on: symptom.started_on || null,
        notes: symptom.notes || null,
      })),
      questions: values.questions.map((question) => question.value),
      info_to_share: values.info_to_share.map((info) => info.value),
      document_ids: values.document_ids,
      consultation_ids: values.consultation_ids,
    },
  };
}

export interface PreparationInputsFormProps {
  preparation?: PreparationOut;
  /** Resolves to true when the inputs were saved (the form is then marked clean). */
  onSubmit: (submission: InputsSubmission, intent: InputsIntent) => Promise<boolean>;
  busy: InputsIntent | null;
}

/** Step 1: everything here is patient-entered (origin "patient"). */
export function PreparationInputsForm({ preparation, onSubmit, busy }: PreparationInputsFormProps) {
  const { t } = useTranslation('preparations');
  const {
    register,
    control,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<InputsFormValues, unknown, InputsFormOutput>({
    resolver: zodResolver(schema),
    defaultValues: toFormValues(preparation),
  });
  const symptoms = useFieldArray({ control, name: 'symptoms' });
  const questions = useFieldArray({ control, name: 'questions' });
  const infos = useFieldArray({ control, name: 'info_to_share' });
  const message = (key: string | undefined) => (key ? t(key) : null);

  const submitWith = (intent: InputsIntent) =>
    handleSubmit(async (values) => {
      const saved = await onSubmit(toSubmission(values), intent);
      if (saved) reset(values);
    });

  const textList = (
    name: 'questions' | 'info_to_share',
    array: {
      fields: readonly { id: string }[];
      remove: (index: number) => void;
      append: (value: { value: string }) => void;
    },
    itemLabel: string,
    addLabel: string,
  ) => (
    <>
      {array.fields.map((field, index) => {
        const label = t(itemLabel, { index: index + 1 });
        return (
          <div key={field.id} className="flex items-start gap-2">
            <FormField
              label={label}
              labelHidden
              error={message(errors[name]?.[index]?.value?.message)}
              className="flex-1"
            >
              <Input maxLength={300} {...register(`${name}.${index}.value`)} />
            </FormField>
            <IconButton
              icon={Trash}
              label={t('inputs.removeItem', { label })}
              onClick={() => array.remove(index)}
            />
          </div>
        );
      })}
      {array.fields.length < MAX_LIST ? (
        <Button
          variant="ghost"
          size="sm"
          leftIcon={Plus}
          className="self-start"
          onClick={() => array.append({ value: '' })}
        >
          {t(addLabel)}
        </Button>
      ) : null}
    </>
  );

  return (
    <form
      noValidate
      onSubmit={(event) => void submitWith('save')(event)}
      className="flex flex-col gap-5"
    >
      <p className="text-sm text-ink-600">{t('inputs.intro')}</p>
      <Card padding="sm" className="flex flex-col gap-5 sm:p-5">
        <FormField label={t('inputs.titleLabel')} required error={message(errors.title?.message)}>
          <Input
            maxLength={200}
            placeholder={t('inputs.titlePlaceholder')}
            {...register('title')}
          />
        </FormField>
        <FormField label={t('inputs.reason')} optional error={message(errors.reason?.message)}>
          <Textarea
            rows={2}
            maxLength={500}
            placeholder={t('inputs.reasonPlaceholder')}
            {...register('reason')}
          />
        </FormField>
      </Card>

      <Card padding="sm" className="sm:p-5">
        <Fieldset
          legend={t('inputs.symptoms')}
          hint={t('inputs.symptomsHint')}
          error={message(errors.symptoms?.root?.message ?? errors.symptoms?.message)}
        >
          {symptoms.fields.map((field, index) => {
            const label = t('inputs.symptomText', { index: index + 1 });
            const fieldErrors = errors.symptoms?.[index];
            return (
              <div
                key={field.id}
                className="flex flex-col gap-3 rounded-lg border border-ink-200 p-3"
              >
                <div className="flex items-start gap-2">
                  <FormField
                    label={label}
                    error={message(fieldErrors?.text?.message)}
                    className="flex-1"
                  >
                    <Input maxLength={300} {...register(`symptoms.${index}.text`)} />
                  </FormField>
                  <IconButton
                    icon={Trash}
                    label={t('inputs.removeItem', { label })}
                    onClick={() => symptoms.remove(index)}
                    className="mt-7"
                  />
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-[12rem_minmax(0,1fr)]">
                  <FormField
                    label={t('inputs.symptomStart')}
                    optional
                    error={message(fieldErrors?.started_on?.message)}
                  >
                    <Input
                      type="date"
                      max={todayIso()}
                      {...register(`symptoms.${index}.started_on`)}
                    />
                  </FormField>
                  <FormField
                    label={t('inputs.symptomNotes')}
                    optional
                    error={message(fieldErrors?.notes?.message)}
                  >
                    <Input maxLength={500} {...register(`symptoms.${index}.notes`)} />
                  </FormField>
                </div>
              </div>
            );
          })}
          {symptoms.fields.length < MAX_LIST ? (
            <Button
              variant="ghost"
              size="sm"
              leftIcon={Plus}
              className="self-start"
              onClick={() => symptoms.append({ text: '', started_on: '', notes: '' })}
            >
              {t('inputs.addSymptom')}
            </Button>
          ) : null}
        </Fieldset>
      </Card>

      <Card padding="sm" className="sm:p-5">
        <Fieldset legend={t('inputs.questions')}>
          {textList('questions', questions, 'inputs.question', 'inputs.addQuestion')}
        </Fieldset>
      </Card>

      <Card padding="sm" className="sm:p-5">
        <Fieldset legend={t('inputs.info')} hint={t('inputs.infoHint')}>
          {textList('info_to_share', infos, 'inputs.infoItem', 'inputs.addInfo')}
        </Fieldset>
      </Card>

      <Card padding="sm" className="grid grid-cols-1 gap-6 sm:p-5 lg:grid-cols-2">
        <DocumentPicker control={control} error={message(errors.document_ids?.message)} />
        <ConsultationPicker control={control} error={message(errors.consultation_ids?.message)} />
      </Card>

      <div className="flex flex-col gap-3 rounded-xl border border-ink-200 bg-white p-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-ink-700" aria-live="polite">
          {isDirty ? t('inputs.unsaved') : null}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button
            type="submit"
            variant={preparation ? 'secondary' : 'primary'}
            leftIcon={Save}
            loading={busy === 'save'}
            disabled={busy !== null && busy !== 'save'}
          >
            {t('inputs.save')}
          </Button>
          {preparation ? (
            <>
              <Button
                variant="secondary"
                leftIcon={ListChecks}
                loading={busy === 'manual'}
                disabled={busy !== null && busy !== 'manual'}
                onClick={() => void submitWith('manual')()}
                title={t('generate.manualHint')}
              >
                {t('generate.manual')}
              </Button>
              <Button
                leftIcon={Sparkles}
                loading={busy === 'generate'}
                disabled={busy !== null && busy !== 'generate'}
                onClick={() => void submitWith('generate')()}
              >
                {preparation.ai_draft ? t('generate.regenerate') : t('generate.action')}
              </Button>
            </>
          ) : null}
        </div>
      </div>
    </form>
  );
}

function SelectionList<T extends { id: number }>({
  control,
  name,
  legend,
  hint,
  error,
  query,
  emptyLabel,
  renderLabel,
}: {
  control: Control<InputsFormValues, unknown, InputsFormOutput>;
  name: Extract<FieldPath<InputsFormValues>, 'document_ids' | 'consultation_ids'>;
  legend: string;
  hint: string;
  error: string | null;
  query: {
    isPending: boolean;
    isError: boolean;
    data: readonly T[] | undefined;
    refetch: () => unknown;
  };
  emptyLabel: string;
  renderLabel: (item: T) => ReactNode;
}) {
  const { t } = useTranslation('preparations');
  const { field } = useController({ control, name });
  const selected = new Set(field.value);
  const toggle = (id: number, checked: boolean) => {
    const next = new Set(selected);
    if (checked) next.add(id);
    else next.delete(id);
    field.onChange([...next]);
  };
  return (
    <Fieldset legend={legend} hint={hint} error={error}>
      {query.isPending ? (
        <Skeleton className="h-11 w-full" />
      ) : query.isError ? (
        <div className="flex flex-wrap items-center gap-2 text-sm text-danger-700">
          {t('inputs.loadError')}
          <Button variant="ghost" size="sm" onClick={() => void query.refetch()}>
            {t('common:actions.retry')}
          </Button>
        </div>
      ) : !query.data || query.data.length === 0 ? (
        <p className="text-sm text-ink-600 italic">{emptyLabel}</p>
      ) : (
        <div className="flex max-h-72 flex-col overflow-y-auto">
          {query.data.map((item) => (
            <Checkbox
              key={item.id}
              name={field.name}
              value={String(item.id)}
              checked={selected.has(item.id)}
              onChange={(event) => toggle(item.id, event.target.checked)}
              onBlur={field.onBlur}
              label={renderLabel(item)}
            />
          ))}
        </div>
      )}
    </Fieldset>
  );
}

function DocumentPicker({
  control,
  error,
}: {
  control: Control<InputsFormValues, unknown, InputsFormOutput>;
  error: string | null;
}) {
  const { t } = useTranslation('preparations');
  const documents = useDocuments();
  return (
    <SelectionList
      control={control}
      name="document_ids"
      legend={t('inputs.documents')}
      hint={t('inputs.documentsHint')}
      error={error}
      query={documents}
      emptyLabel={t('inputs.noDocuments')}
      renderLabel={(document) => (
        <>
          {document.title}{' '}
          <span className="text-ink-600">
            ({t(`common:enum.DocumentCategory.${document.category}`)})
          </span>
        </>
      )}
    />
  );
}

function ConsultationPicker({
  control,
  error,
}: {
  control: Control<InputsFormValues, unknown, InputsFormOutput>;
  error: string | null;
}) {
  const { t, i18n } = useTranslation('preparations');
  const consultations = useConsultations();
  return (
    <SelectionList
      control={control}
      name="consultation_ids"
      legend={t('inputs.consultations')}
      hint={t('inputs.consultationsHint')}
      error={error}
      query={consultations}
      emptyLabel={t('inputs.noConsultations')}
      renderLabel={(consultation) =>
        t('inputs.consultationLabel', {
          date: formatDate(consultation.consulted_at, 'date', i18n.language),
          who:
            consultation.doctor_name ??
            consultation.provider_name ??
            consultation.center_name ??
            t('inputs.unknownProvider'),
        })
      }
    />
  );
}
