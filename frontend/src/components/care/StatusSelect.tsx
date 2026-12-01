import { useId } from 'react';
import { useTranslation } from 'react-i18next';

import { Select } from '@/components/ui';

export interface StatusSelectProps<T extends string> {
  /** i18n enum name in `common:enum.*` (e.g. "CarePlanStatus"). */
  enumName: string;
  values: readonly T[];
  value: T;
  onChange: (value: T) => void;
  disabled?: boolean;
  /** Visible label (defaults to "Statut"). */
  label?: string;
}

/** Compact labelled select that changes the status of an item immediately. */
export function StatusSelect<T extends string>({
  enumName,
  values,
  value,
  onChange,
  disabled,
  label,
}: StatusSelectProps<T>) {
  const { t } = useTranslation('care');
  const id = useId();
  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="text-sm font-medium text-ink-700">
        {label ?? t('fields.status')}
      </label>
      <Select
        id={id}
        value={value}
        disabled={disabled}
        className="w-auto min-w-36"
        onChange={(event) => onChange(event.target.value as T)}
        options={values.map((item: string) => ({
          value: item,
          label: t(`common:enum.${enumName}.${item}`),
        }))}
      />
    </div>
  );
}
