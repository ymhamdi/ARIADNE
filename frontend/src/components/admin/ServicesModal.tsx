import { zodResolver } from '@hookform/resolvers/zod';
import { Pencil, Plus, Power, PowerOff } from 'lucide-react';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import { orNull } from '@/components/care/careUtils';
import {
  Alert,
  applyApiFieldErrors,
  Badge,
  Button,
  ConfirmDialog,
  DateText,
  FormField,
  Input,
  Modal,
  Select,
  Switch,
  Textarea,
  useToast,
} from '@/components/ui';
import { useCreateService, useDeleteService, useUpdateService } from '@/services/api/admin';
import { useSpecialties } from '@/services/api/directory';
import { SERVICE_TYPES, type CenterOut, type ServiceCreate, type ServiceOut } from '@/types/api';

import { fromTri, toTri, triOptions, triState } from './triState';

const schema = z.object({
  specialty_code: z.string().min(1, 'validation.specialtyRequired'),
  name: z.string().trim().min(2, 'validation.nameRequired').max(200, 'validation.max200'),
  service_type: z.enum(SERVICE_TYPES),
  description: z.string().trim(),
  telemedicine_available: triState,
  appointment_required: triState,
  availability_info: z.string().trim().max(300, 'validation.max300'),
  availability_verified: z.boolean(),
});
type Values = z.infer<typeof schema>;

function ServiceForm({
  centerId,
  service,
  onDone,
}: {
  centerId: number;
  service: ServiceOut | null;
  onDone: () => void;
}) {
  const { t } = useTranslation('admin');
  const toast = useToast();
  const specialties = useSpecialties({ staleTime: 60 * 60 * 1000 });
  const create = useCreateService();
  const update = useUpdateService();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      specialty_code: service?.specialty_code ?? '',
      name: service?.name ?? '',
      service_type: service?.service_type ?? 'consultation',
      description: service?.description ?? '',
      telemedicine_available: toTri(service?.telemedicine_available),
      appointment_required: toTri(service?.appointment_required),
      availability_info: service?.availability_info ?? '',
      availability_verified: service ? service.availability_verified_at !== null : false,
    },
  });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    const input: ServiceCreate = {
      specialty_code: values.specialty_code,
      name: values.name,
      service_type: values.service_type,
      description: orNull(values.description),
      telemedicine_available: fromTri(values.telemedicine_available),
      appointment_required: fromTri(values.appointment_required),
      availability_info: orNull(values.availability_info),
      availability_verified: values.availability_verified,
    };
    const handlers = {
      onSuccess: () => {
        toast.success(t(service ? 'services.updated' : 'services.created', { name: values.name }));
        onDone();
      },
      onError: (error: Error) => {
        if (!applyApiFieldErrors(error, setError, Object.keys(schema.shape) as (keyof Values)[])) {
          setFormError(error.message);
        }
      },
    };
    if (service) {
      update.mutate(
        { id: service.id, input: { ...input, is_active: service.is_active } },
        handlers,
      );
    } else {
      create.mutate({ centerId, input }, handlers);
    }
  });

  return (
    <form
      noValidate
      onSubmit={(event) => void onSubmit(event)}
      className="grid gap-4 rounded-xl border border-brand-100 bg-brand-50 p-4 sm:grid-cols-2"
      aria-label={t(service ? 'services.editTitle' : 'services.createTitle')}
    >
      <h3 className="font-semibold text-ink-900 sm:col-span-2">
        {t(service ? 'services.editTitle' : 'services.createTitle')}
      </h3>
      {formError ? (
        <Alert variant="danger" live className="sm:col-span-2">
          {formError}
        </Alert>
      ) : null}
      <FormField label={t('services.fields.name')} required error={fe(errors.name?.message)}>
        <Input autoComplete="off" {...register('name')} />
      </FormField>
      <FormField
        label={t('services.fields.specialty')}
        required
        error={fe(errors.specialty_code?.message)}
      >
        <Select
          placeholder={t('centers.choose')}
          {...register('specialty_code')}
          options={(specialties.data ?? []).map((s) => ({ value: s.code, label: s.name_fr }))}
        />
      </FormField>
      <FormField label={t('services.fields.type')} required>
        <Select
          {...register('service_type')}
          options={SERVICE_TYPES.map((type) => ({
            value: type,
            label: t(`common:enum.ServiceType.${type}`),
          }))}
        />
      </FormField>
      <FormField label={t('services.fields.telemedicine')}>
        <Select {...register('telemedicine_available')} options={triOptions(t)} />
      </FormField>
      <FormField label={t('services.fields.appointment')}>
        <Select {...register('appointment_required')} options={triOptions(t)} />
      </FormField>
      <FormField
        label={t('services.fields.availability')}
        optional
        error={fe(errors.availability_info?.message)}
      >
        <Input autoComplete="off" {...register('availability_info')} />
      </FormField>
      <FormField label={t('services.fields.description')} optional className="sm:col-span-2">
        <Textarea rows={2} {...register('description')} />
      </FormField>
      <div className="sm:col-span-2">
        <Switch
          label={t('services.fields.verified')}
          description={t('services.fields.verifiedHint')}
          {...register('availability_verified')}
        />
      </div>
      <div className="flex flex-wrap justify-end gap-2 sm:col-span-2">
        <Button variant="secondary" onClick={onDone}>
          {t('common:actions.cancel')}
        </Button>
        <Button type="submit" loading={create.isPending || update.isPending}>
          {t('common:actions.save')}
        </Button>
      </div>
    </form>
  );
}

function Fact({ label, value }: { label: string; value: boolean | null }) {
  const { t } = useTranslation('admin');
  return (
    <span>
      {label} :{' '}
      <span className="font-medium text-ink-900">
        {value === null ? t('common:ui.notAvailable') : t(value ? 'common:ui.yes' : 'common:ui.no')}
      </span>
    </span>
  );
}

/** Services of one centre (inactive ones included): add, edit, deactivate / re-activate. */
export function ServicesModal({ center, onClose }: { center: CenterOut; onClose: () => void }) {
  const { t } = useTranslation('admin');
  const toast = useToast();
  const remove = useDeleteService();
  const update = useUpdateService();
  const [editing, setEditing] = useState<ServiceOut | 'new' | null>(null);
  const [deactivating, setDeactivating] = useState<ServiceOut | null>(null);

  const reactivate = (service: ServiceOut) =>
    update.mutate(
      {
        id: service.id,
        input: {
          specialty_code: service.specialty_code,
          name: service.name,
          service_type: service.service_type,
          description: service.description,
          telemedicine_available: service.telemedicine_available,
          appointment_required: service.appointment_required,
          availability_info: service.availability_info,
          availability_verified: service.availability_verified_at !== null,
          is_active: true,
        },
      },
      {
        onSuccess: () => toast.success(t('services.reactivated', { name: service.name })),
        onError: (error) => toast.error(t('services.failed'), error.message),
      },
    );

  return (
    <Modal
      open
      onClose={onClose}
      size="xl"
      title={t('services.title', { name: center.name })}
      description={t('services.intro')}
      footer={
        <Button variant="secondary" onClick={onClose}>
          {t('common:actions.close')}
        </Button>
      }
    >
      <div className="flex flex-col gap-4">
        {editing ? (
          <ServiceForm
            key={editing === 'new' ? 'new' : editing.id}
            centerId={center.id}
            service={editing === 'new' ? null : editing}
            onDone={() => setEditing(null)}
          />
        ) : (
          <div>
            <Button leftIcon={Plus} onClick={() => setEditing('new')}>
              {t('services.add')}
            </Button>
          </div>
        )}
        {center.services.length === 0 ? (
          <p className="text-sm text-ink-600">{t('services.empty')}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {center.services.map((service) => (
              <li
                key={service.id}
                className="flex flex-wrap items-start gap-3 rounded-lg border border-ink-200 bg-white p-3"
              >
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-2 font-semibold text-ink-900">
                    {service.name}
                    <Badge tone={service.is_active ? 'success' : 'neutral'} size="sm">
                      {t(service.is_active ? 'services.active' : 'services.inactive')}
                    </Badge>
                  </p>
                  <p className="text-sm text-ink-600">
                    {service.specialty_name} ·{' '}
                    {t(`common:enum.ServiceType.${service.service_type}`)}
                  </p>
                  <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-700">
                    <Fact
                      label={t('services.fields.telemedicine')}
                      value={service.telemedicine_available}
                    />
                    <Fact
                      label={t('services.fields.appointment')}
                      value={service.appointment_required}
                    />
                    <span>
                      {t('services.availabilityState')} :{' '}
                      {service.availability_verified_at ? (
                        <span className="font-medium text-success-700">
                          {t('services.verifiedOn')}{' '}
                          <DateText value={service.availability_verified_at} format="date" />
                        </span>
                      ) : (
                        <span className="font-medium text-ink-900">
                          {t('services.notVerified')}
                        </span>
                      )}
                    </span>
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    leftIcon={Pencil}
                    onClick={() => setEditing(service)}
                    aria-label={t('services.editNamed', { name: service.name })}
                  >
                    {t('common:actions.edit')}
                  </Button>
                  {service.is_active ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      leftIcon={PowerOff}
                      onClick={() => setDeactivating(service)}
                      aria-label={t('services.deactivateNamed', { name: service.name })}
                    >
                      {t('services.deactivate')}
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      variant="ghost"
                      leftIcon={Power}
                      disabled={update.isPending}
                      onClick={() => reactivate(service)}
                      aria-label={t('services.reactivateNamed', { name: service.name })}
                    >
                      {t('services.reactivate')}
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      <ConfirmDialog
        open={deactivating !== null}
        title={t('services.deactivateTitle', { name: deactivating?.name ?? '' })}
        description={t('services.deactivateBody')}
        confirmLabel={t('services.deactivate')}
        loading={remove.isPending}
        onCancel={() => setDeactivating(null)}
        onConfirm={() => {
          if (!deactivating) return;
          remove.mutate(deactivating.id, {
            onSuccess: () => {
              toast.success(t('services.deactivated', { name: deactivating.name }));
              setDeactivating(null);
            },
            onError: (error) => {
              toast.error(t('services.failed'), error.message);
              setDeactivating(null);
            },
          });
        }}
      />
    </Modal>
  );
}
