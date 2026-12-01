import { zodResolver } from '@hookform/resolvers/zod';
import { Search } from 'lucide-react';
import { useId } from 'react';
import { useController, useForm, type Control } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import { Button, Checkbox, Fieldset, FormField, Input, Select } from '@/components/ui';
import { useGovernorates, useSpecialties } from '@/services/api/directory';
import {
  PREFERENCE_CODES,
  SERVICE_TYPES,
  type PreferenceCode,
  type ServiceType,
  type StructuredCriteriaIn,
} from '@/types/api';

const schema = z
  .object({
    specialty_code: z.string(),
    service_type: z.string(),
    location: z.string().trim().max(120, 'validation.locationMax'),
    preferences: z.array(z.enum(PREFERENCE_CODES)),
  })
  .refine((values) => values.specialty_code !== '' || values.service_type !== '', {
    message: 'validation.serviceRequired',
    path: ['specialty_code'],
  });
type StructuredInput = z.input<typeof schema>;
type StructuredOutput = z.output<typeof schema>;

export interface StructuredSearchFormProps {
  onSearch: (criteria: StructuredCriteriaIn) => void;
  pending: boolean;
  /** Pre-filled criteria (e.g. the ones the AI extracted, to complete them without AI). */
  initial?: StructuredCriteriaIn;
}

function isServiceType(value: string): value is ServiceType {
  return (SERVICE_TYPES as readonly string[]).includes(value);
}

/** Structured search (no LLM): same endpoint as the AI mode, with `criteria` instead of `query`. */
export function StructuredSearchForm({ onSearch, pending, initial }: StructuredSearchFormProps) {
  const { t } = useTranslation('navigator');
  const listId = useId();
  const specialties = useSpecialties();
  const governorates = useGovernorates();
  const {
    register,
    handleSubmit,
    control,
    formState: { errors },
  } = useForm<StructuredInput, unknown, StructuredOutput>({
    resolver: zodResolver(schema),
    defaultValues: {
      specialty_code: initial?.specialty_code ?? '',
      service_type: initial?.service_type ?? '',
      location: initial?.location ?? '',
      preferences: initial?.preferences ?? [],
    },
  });

  const submit = handleSubmit((values) =>
    onSearch({
      specialty_code: values.specialty_code || null,
      service_type: isServiceType(values.service_type) ? values.service_type : null,
      location: values.location || null,
      preferences: values.preferences,
    }),
  );

  const specialtyError = errors.specialty_code?.message
    ? t(errors.specialty_code.message)
    : specialties.isError
      ? t('structured.referenceError')
      : null;

  return (
    <form noValidate onSubmit={submit} className="flex flex-col gap-5">
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <FormField label={t('structured.specialty')} error={specialtyError}>
          <Select
            placeholder={
              specialties.isPending ? t('common:ui.loading') : t('structured.specialtyPlaceholder')
            }
            options={(specialties.data ?? []).map((s) => ({ value: s.code, label: s.name_fr }))}
            {...register('specialty_code')}
          />
        </FormField>
        <FormField label={t('structured.serviceType')}>
          <Select
            placeholder={t('structured.serviceTypePlaceholder')}
            options={SERVICE_TYPES.map((code) => ({
              value: code,
              label: t(`common:enum.ServiceType.${code}`),
            }))}
            {...register('service_type')}
          />
        </FormField>
        <FormField
          label={t('structured.location')}
          hint={t('structured.locationHint')}
          error={errors.location?.message ? t(errors.location.message) : null}
          className="sm:col-span-2"
        >
          <Input list={listId} autoComplete="off" maxLength={120} {...register('location')} />
        </FormField>
        <datalist id={listId}>
          {(governorates.data ?? []).map((g) => (
            <option key={g.name} value={g.name} />
          ))}
        </datalist>
      </div>
      <PreferenceCheckboxes control={control} />
      <div className="flex justify-end">
        <Button type="submit" leftIcon={Search} loading={pending}>
          {t('structured.submit')}
        </Button>
      </div>
    </form>
  );
}

/** Checkbox group kept as an array even with a single checked value. */
function PreferenceCheckboxes({
  control,
}: {
  control: Control<StructuredInput, unknown, StructuredOutput>;
}) {
  const { t } = useTranslation('navigator');
  const { field } = useController({ control, name: 'preferences' });
  const selected = new Set<PreferenceCode>(field.value);
  const toggle = (code: PreferenceCode, checked: boolean) => {
    const next = new Set(selected);
    if (checked) next.add(code);
    else next.delete(code);
    field.onChange(PREFERENCE_CODES.filter((value) => next.has(value)));
  };
  return (
    <Fieldset legend={t('structured.preferences')} hint={t('structured.preferencesHint')}>
      <div className="grid grid-cols-1 gap-x-6 sm:grid-cols-2">
        {PREFERENCE_CODES.map((code) => (
          <Checkbox
            key={code}
            name={field.name}
            value={code}
            checked={selected.has(code)}
            onChange={(event) => toggle(code, event.target.checked)}
            onBlur={field.onBlur}
            label={t(`common:enum.PreferenceCode.${code}`)}
          />
        ))}
      </div>
    </Fieldset>
  );
}
