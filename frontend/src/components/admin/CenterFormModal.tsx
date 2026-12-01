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
  Checkbox,
  Fieldset,
  FormField,
  Input,
  Modal,
  Select,
  Switch,
  useToast,
} from '@/components/ui';
import { useCreateCenter, useUpdateCenter, type CenterReplace } from '@/services/api/admin';
import { useGovernorates } from '@/services/api/directory';
import {
  CENTER_TYPES,
  CENTER_VERIFICATIONS,
  type CenterCreate,
  type CenterOut,
  type CenterType,
} from '@/types/api';

import { fromTri, toTri, triOptions, triState } from './triState';

const LANGUAGE_CODES = ['ar', 'fr', 'en'] as const;

function numberIn(min: number, max: number, message: string) {
  return z
    .string()
    .trim()
    .refine(
      (v) => v === '' || (Number.isFinite(Number(v)) && Number(v) >= min && Number(v) <= max),
      message,
    );
}

export const centerSchema = z.object({
  name: z.string().trim().min(2, 'validation.nameRequired').max(200, 'validation.max200'),
  center_type: z
    .string()
    .refine((v) => (CENTER_TYPES as readonly string[]).includes(v), 'validation.typeRequired'),
  governorate: z.string().min(1, 'validation.governorateRequired'),
  city: z.string().trim().min(1, 'validation.cityRequired').max(80, 'validation.max80'),
  address: z.string().trim().max(300, 'validation.max300'),
  phone: z.string().trim().max(40, 'validation.max40'),
  email: z
    .string()
    .trim()
    .refine((v) => v === '' || z.email().safeParse(v).success, 'validation.emailInvalid'),
  latitude: numberIn(-90, 90, 'validation.latitude'),
  longitude: numberIn(-180, 180, 'validation.longitude'),
  coordinates_are_approximate: z.boolean(),
  languages: z.array(z.enum(LANGUAGE_CODES)),
  wheelchair_accessible: triState,
  public_transport_accessible: triState,
  parking_available: triState,
  cnam_convention: triState,
  public_transport_info: z.string().trim().max(300, 'validation.max300'),
  opening_hours: z.string().trim().max(300, 'validation.max300'),
  cost_info: z.string().trim().max(300, 'validation.max300'),
  source: z.string().trim().min(3, 'validation.sourceRequired').max(300, 'validation.max300'),
  source_url: z
    .string()
    .trim()
    .max(500, 'validation.max500')
    .refine((v) => v === '' || /^https?:\/\/\S+$/.test(v), 'validation.url'),
  verification_status: z.enum(CENTER_VERIFICATIONS),
  is_active: z.boolean(),
});
type Values = z.infer<typeof centerSchema>;
const FIELDS = Object.keys(centerSchema.shape) as (keyof Values)[];

function toValues(center: CenterOut | null): Values {
  return {
    name: center?.name ?? '',
    center_type: center?.center_type ?? '',
    governorate: center?.governorate ?? '',
    city: center?.city ?? '',
    address: center?.address ?? '',
    phone: center?.phone ?? '',
    email: center?.email ?? '',
    latitude: center?.latitude?.toString() ?? '',
    longitude: center?.longitude?.toString() ?? '',
    coordinates_are_approximate: center?.coordinates_are_approximate ?? true,
    languages: center?.languages ?? ['ar', 'fr'],
    wheelchair_accessible: toTri(center?.wheelchair_accessible),
    public_transport_accessible: toTri(center?.public_transport_accessible),
    parking_available: toTri(center?.parking_available),
    cnam_convention: toTri(center?.cnam_convention),
    public_transport_info: center?.public_transport_info ?? '',
    opening_hours: center?.opening_hours ?? '',
    cost_info: center?.cost_info ?? '',
    source: center?.source ?? '',
    source_url: center?.source_url ?? '',
    verification_status: center?.verification_status ?? 'unverified',
    is_active: center?.is_active ?? true,
  };
}

function toCreate(v: Values): CenterCreate {
  return {
    name: v.name,
    center_type: v.center_type as CenterType,
    governorate: v.governorate,
    city: v.city,
    address: orNull(v.address),
    phone: orNull(v.phone),
    email: orNull(v.email),
    latitude: v.latitude === '' ? null : Number(v.latitude),
    longitude: v.longitude === '' ? null : Number(v.longitude),
    coordinates_are_approximate: v.coordinates_are_approximate,
    languages: v.languages,
    wheelchair_accessible: fromTri(v.wheelchair_accessible),
    public_transport_accessible: fromTri(v.public_transport_accessible),
    parking_available: fromTri(v.parking_available),
    cnam_convention: fromTri(v.cnam_convention),
    public_transport_info: orNull(v.public_transport_info),
    opening_hours: orNull(v.opening_hours),
    cost_info: orNull(v.cost_info),
    source: v.source,
    source_url: orNull(v.source_url),
    verification_status: v.verification_status,
  };
}

/** Full PUT body from a stored centre (used to re-activate without touching anything else). */
export function centerToReplace(
  center: CenterOut,
  overrides: Partial<CenterReplace> = {},
): CenterReplace {
  return {
    ...toCreate(toValues(center)),
    languages: center.languages,
    verification_status: center.verification_status,
    is_active: center.is_active,
    ...overrides,
  };
}

/** Create or edit a directory centre. PUT is a full replacement: every field is always sent. */
export function CenterFormModal({
  center,
  onClose,
}: {
  center: CenterOut | null;
  onClose: () => void;
}) {
  const { t } = useTranslation('admin');
  const toast = useToast();
  const governorates = useGovernorates({ staleTime: 60 * 60 * 1000 });
  const create = useCreateCenter();
  const update = useUpdateCenter();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(centerSchema), defaultValues: toValues(center) });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    const handlers = {
      onSuccess: (saved: CenterOut) => {
        toast.success(t(center ? 'centers.updated' : 'centers.created', { name: saved.name }));
        onClose();
      },
      onError: (error: Error) => {
        if (!applyApiFieldErrors(error, setError, FIELDS)) setFormError(error.message);
      },
    };
    if (center) {
      update.mutate(
        {
          id: center.id,
          input: {
            ...toCreate(values),
            languages: values.languages,
            verification_status: values.verification_status,
            is_active: values.is_active,
          },
        },
        handlers,
      );
    } else {
      create.mutate(toCreate(values), handlers);
    }
  });

  const tri = triOptions(t);
  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={center ? t('centers.editTitle', { name: center.name }) : t('centers.createTitle')}
      description={t('centers.formIntro')}
      onSubmit={(event) => void onSubmit(event)}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('common:actions.cancel')}
          </Button>
          <Button type="submit" loading={create.isPending || update.isPending}>
            {t('common:actions.save')}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-6">
        {formError ? (
          <Alert variant="danger" live>
            {formError}
          </Alert>
        ) : null}
        <section className="grid gap-4 sm:grid-cols-2" aria-label={t('centers.sections.identity')}>
          <FormField
            label={t('centers.fields.name')}
            required
            error={fe(errors.name?.message)}
            className="sm:col-span-2"
          >
            <Input autoComplete="off" {...register('name')} />
          </FormField>
          <FormField
            label={t('centers.fields.center_type')}
            required
            error={fe(errors.center_type?.message)}
          >
            <Select
              placeholder={t('centers.choose')}
              {...register('center_type')}
              options={CENTER_TYPES.map((type) => ({
                value: type,
                label: t(`common:enum.CenterType.${type}`),
              }))}
            />
          </FormField>
          <FormField label={t('centers.fields.verification_status')} required>
            <Select
              {...register('verification_status')}
              options={CENTER_VERIFICATIONS.map((s) => ({
                value: s,
                label: t(`common:enum.CenterVerification.${s}`),
              }))}
            />
          </FormField>
          <FormField
            label={t('centers.fields.governorate')}
            required
            error={fe(errors.governorate?.message)}
          >
            <Select
              placeholder={t('centers.choose')}
              {...register('governorate')}
              options={(governorates.data ?? []).map((g) => ({ value: g.name, label: g.name }))}
            />
          </FormField>
          <FormField label={t('centers.fields.city')} required error={fe(errors.city?.message)}>
            <Input autoComplete="off" {...register('city')} />
          </FormField>
          <FormField
            label={t('centers.fields.address')}
            optional
            error={fe(errors.address?.message)}
            className="sm:col-span-2"
          >
            <Input autoComplete="off" {...register('address')} />
          </FormField>
          <FormField label={t('centers.fields.phone')} optional error={fe(errors.phone?.message)}>
            <Input type="tel" autoComplete="off" {...register('phone')} />
          </FormField>
          <FormField label={t('centers.fields.email')} optional error={fe(errors.email?.message)}>
            <Input type="email" autoComplete="off" {...register('email')} />
          </FormField>
          <FormField
            label={t('centers.fields.latitude')}
            optional
            error={fe(errors.latitude?.message)}
          >
            <Input inputMode="decimal" autoComplete="off" {...register('latitude')} />
          </FormField>
          <FormField
            label={t('centers.fields.longitude')}
            optional
            error={fe(errors.longitude?.message)}
          >
            <Input inputMode="decimal" autoComplete="off" {...register('longitude')} />
          </FormField>
          <div className="sm:col-span-2">
            <Switch
              label={t('centers.fields.coordinates_are_approximate')}
              description={t('centers.fields.coordinatesHint')}
              {...register('coordinates_are_approximate')}
            />
          </div>
        </section>

        <section className="grid gap-4 sm:grid-cols-2" aria-label={t('centers.sections.access')}>
          <Fieldset
            legend={t('centers.fields.languages')}
            hint={t('centers.fields.languagesHint')}
            className="sm:col-span-2"
          >
            <div className="flex flex-wrap gap-x-6">
              {LANGUAGE_CODES.map((code) => (
                <Checkbox
                  key={code}
                  value={code}
                  label={t(`common:enum.Language.${code}`)}
                  {...register('languages')}
                />
              ))}
            </div>
          </Fieldset>
          <FormField label={t('centers.fields.wheelchair_accessible')}>
            <Select {...register('wheelchair_accessible')} options={tri} />
          </FormField>
          <FormField label={t('centers.fields.public_transport_accessible')}>
            <Select {...register('public_transport_accessible')} options={tri} />
          </FormField>
          <FormField label={t('centers.fields.parking_available')}>
            <Select {...register('parking_available')} options={tri} />
          </FormField>
          <FormField label={t('centers.fields.cnam_convention')}>
            <Select {...register('cnam_convention')} options={tri} />
          </FormField>
          <FormField
            label={t('centers.fields.public_transport_info')}
            optional
            error={fe(errors.public_transport_info?.message)}
          >
            <Input autoComplete="off" {...register('public_transport_info')} />
          </FormField>
          <FormField
            label={t('centers.fields.opening_hours')}
            optional
            error={fe(errors.opening_hours?.message)}
          >
            <Input autoComplete="off" {...register('opening_hours')} />
          </FormField>
          <FormField
            label={t('centers.fields.cost_info')}
            optional
            error={fe(errors.cost_info?.message)}
            className="sm:col-span-2"
          >
            <Input autoComplete="off" {...register('cost_info')} />
          </FormField>
        </section>

        <section className="grid gap-4 sm:grid-cols-2" aria-label={t('centers.sections.source')}>
          <FormField
            label={t('centers.fields.source')}
            hint={t('centers.fields.sourceHint')}
            required
            error={fe(errors.source?.message)}
          >
            <Input autoComplete="off" {...register('source')} />
          </FormField>
          <FormField
            label={t('centers.fields.source_url')}
            optional
            error={fe(errors.source_url?.message)}
          >
            <Input type="url" autoComplete="off" {...register('source_url')} />
          </FormField>
          {center ? (
            <div className="sm:col-span-2">
              <Switch
                label={t('centers.fields.is_active')}
                description={t('centers.fields.isActiveHint')}
                {...register('is_active')}
              />
            </div>
          ) : null}
        </section>
      </div>
    </Modal>
  );
}
