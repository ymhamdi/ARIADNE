import { RotateCcw } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Button, Fieldset, FormField, Input, Select, Switch } from '@/components/ui';
import {
  CENTER_TYPES,
  SERVICE_TYPES,
  type CenterFilters,
  type CenterType,
  type DirectoryLanguage,
  type GovernorateOut,
  type ServiceType,
  type SpecialtyOut,
} from '@/types/api';

export interface DirectoryFilterValues {
  q: string;
  governorate: string;
  specialty: string;
  center_type: '' | CenterType;
  service_type: '' | ServiceType;
  language: '' | DirectoryLanguage;
  wheelchair: boolean;
  public_transport: boolean;
  telemedicine: boolean;
  cnam: boolean;
}

export const EMPTY_DIRECTORY_FILTERS: DirectoryFilterValues = {
  q: '',
  governorate: '',
  specialty: '',
  center_type: '',
  service_type: '',
  language: '',
  wheelchair: false,
  public_transport: false,
  telemedicine: false,
  cnam: false,
};

const TOGGLES = ['wheelchair', 'public_transport', 'telemedicine', 'cnam'] as const;
const TOGGLE_LABELS: Record<(typeof TOGGLES)[number], string> = {
  wheelchair: 'filters.wheelchair',
  public_transport: 'filters.publicTransport',
  telemedicine: 'filters.telemedicine',
  cnam: 'filters.cnam',
};
const LANGUAGES: DirectoryLanguage[] = ['ar', 'fr', 'en'];

/** Query parameters of GET /directory/centers (blank values and unchecked toggles are omitted). */
export function toCenterFilters(values: DirectoryFilterValues): CenterFilters {
  const filters: CenterFilters = {};
  const q = values.q.trim();
  if (q) filters.q = q;
  if (values.governorate) filters.governorate = values.governorate;
  if (values.specialty) filters.specialty = values.specialty;
  if (values.center_type) filters.center_type = values.center_type;
  if (values.service_type) filters.service_type = values.service_type;
  if (values.language) filters.language = values.language;
  for (const toggle of TOGGLES) if (values[toggle]) filters[toggle] = true;
  return filters;
}

export function countActiveFilters(values: DirectoryFilterValues): number {
  return Object.keys(toCenterFilters(values)).length;
}

export interface DirectoryFiltersProps {
  value: DirectoryFilterValues;
  onChange: (next: DirectoryFilterValues) => void;
  governorates: readonly GovernorateOut[];
  specialties: readonly SpecialtyOut[];
}

/** Controlled filter form: every change applies immediately (text search is debounced by the page). */
export function DirectoryFilters({
  value,
  onChange,
  governorates,
  specialties,
}: DirectoryFiltersProps) {
  const { t } = useTranslation('directory');
  const set = <K extends keyof DirectoryFilterValues>(key: K, next: DirectoryFilterValues[K]) =>
    onChange({ ...value, [key]: next });

  return (
    <form
      role="search"
      aria-label={t('filters.title')}
      className="flex flex-col gap-4"
      onSubmit={(event) => event.preventDefault()}
    >
      <FormField label={t('filters.q')}>
        <Input
          type="search"
          value={value.q}
          placeholder={t('filters.qPlaceholder')}
          onChange={(event) => set('q', event.target.value)}
          maxLength={200}
        />
      </FormField>
      <FormField label={t('filters.governorate')}>
        <Select
          value={value.governorate}
          onChange={(event) => set('governorate', event.target.value)}
          placeholder={t('filters.any')}
          options={governorates.map((g) => ({ value: g.name, label: g.name }))}
        />
      </FormField>
      <FormField label={t('filters.specialty')}>
        <Select
          value={value.specialty}
          onChange={(event) => set('specialty', event.target.value)}
          placeholder={t('filters.anyFeminine')}
          options={specialties.map((s) => ({ value: s.code, label: s.name_fr }))}
        />
      </FormField>
      <FormField label={t('filters.centerType')}>
        <Select
          value={value.center_type}
          onChange={(event) => set('center_type', event.target.value as '' | CenterType)}
          placeholder={t('filters.any')}
          options={CENTER_TYPES.map((code) => ({
            value: code,
            label: t(`common:enum.CenterType.${code}`),
          }))}
        />
      </FormField>
      <FormField label={t('filters.serviceType')}>
        <Select
          value={value.service_type}
          onChange={(event) => set('service_type', event.target.value as '' | ServiceType)}
          placeholder={t('filters.any')}
          options={SERVICE_TYPES.map((code) => ({
            value: code,
            label: t(`common:enum.ServiceType.${code}`),
          }))}
        />
      </FormField>
      <FormField label={t('filters.language')}>
        <Select
          value={value.language}
          onChange={(event) => set('language', event.target.value as '' | DirectoryLanguage)}
          placeholder={t('filters.anyFeminine')}
          options={LANGUAGES.map((code) => ({
            value: code,
            label: t(`common:enum.Language.${code}`),
          }))}
        />
      </FormField>
      <Fieldset legend={t('filters.toggles')} hint={t('filters.togglesHint')}>
        {TOGGLES.map((toggle) => (
          <Switch
            key={toggle}
            label={t(TOGGLE_LABELS[toggle])}
            checked={value[toggle]}
            onChange={(event) => set(toggle, event.target.checked)}
          />
        ))}
      </Fieldset>
      <Button
        variant="secondary"
        leftIcon={RotateCcw}
        disabled={countActiveFilters(value) === 0}
        onClick={() => onChange(EMPTY_DIRECTORY_FILTERS)}
      >
        {t('filters.reset')}
      </Button>
    </form>
  );
}
