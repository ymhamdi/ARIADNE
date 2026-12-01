import { zodResolver } from '@hookform/resolvers/zod';
import { KeyRound, Save, Trash } from 'lucide-react';
import { useMemo, useState, type ReactNode } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router';
import { z } from 'zod';

import {
  Alert,
  applyApiFieldErrors,
  Badge,
  Button,
  Card,
  CardHeader,
  Checkbox,
  ConfirmDialog,
  DateText,
  ErrorState,
  Fieldset,
  FormField,
  Input,
  PageHeader,
  PasswordInput,
  Select,
  useToast,
  VerificationBadge,
} from '@/components/ui';
import { useAuth, useCurrentUser } from '@/contexts/AuthContext';
import { currentLanguage, setLanguage } from '@/i18n';
import { useGovernorates } from '@/services/api/directory';
import { useChangePassword, useDeleteMe, useUpdateMe } from '@/services/api/users';
import { LANGUAGES, PREFERENCE_CODES, type UserOut, type UserUpdate } from '@/types/api';

import { fullNameField, newPasswordField, phoneField, useFieldError } from '../auth/validation';

const MIN_BIRTH_YEAR = 1900;
const MAX_BIRTH_YEAR = new Date().getFullYear();

const detailsSchema = z.object({
  full_name: fullNameField,
  phone: phoneField,
  preferred_language: z.enum(LANGUAGES),
  birth_year: z
    .string()
    .trim()
    .refine(
      (value) =>
        value === '' ||
        (/^\d{4}$/.test(value) &&
          Number(value) >= MIN_BIRTH_YEAR &&
          Number(value) <= MAX_BIRTH_YEAR),
      'validation.birthYearInvalid',
    ),
  governorate: z.string(),
  city: z.string().trim().max(120, 'validation.cityMax'),
  accessibility_needs: z.array(z.enum(PREFERENCE_CODES)),
});
type DetailsInput = z.input<typeof detailsSchema>;
type DetailsOutput = z.output<typeof detailsSchema>;
const DETAIL_FIELDS = [
  'full_name',
  'phone',
  'preferred_language',
  'birth_year',
  'governorate',
  'city',
] as const;

const passwordSchema = z
  .object({
    current_password: z.string().min(1, 'validation.currentPasswordRequired'),
    new_password: newPasswordField,
    confirm: z.string(),
  })
  .superRefine((values, ctx) => {
    if (values.confirm !== values.new_password) {
      ctx.addIssue({ code: 'custom', path: ['confirm'], message: 'validation.passwordMismatch' });
    }
    if (values.new_password && values.new_password === values.current_password) {
      ctx.addIssue({ code: 'custom', path: ['new_password'], message: 'validation.passwordSame' });
    }
  });
type PasswordInputValues = z.input<typeof passwordSchema>;
type PasswordOutputValues = z.output<typeof passwordSchema>;

function toDetailsValues(user: UserOut): DetailsInput {
  const profile = user.patient_profile;
  return {
    full_name: user.full_name,
    phone: user.phone ?? '',
    preferred_language: user.preferred_language,
    birth_year: profile?.birth_year ? String(profile.birth_year) : '',
    governorate: profile?.governorate ?? '',
    city: profile?.city ?? '',
    accessibility_needs: profile?.accessibility_needs ?? [],
  };
}

function InfoRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 py-3 first:pt-0 last:pb-0">
      <dt className="text-sm text-ink-600">{label}</dt>
      <dd className="text-sm font-medium break-words text-ink-900">{children}</dd>
    </div>
  );
}

function AccountCard({ user }: { user: UserOut }) {
  const { t } = useTranslation('auth');
  const doctor = user.doctor_profile;
  return (
    <div className="flex flex-col gap-6">
      <Card as="section" aria-labelledby="account-title">
        <CardHeader titleId="account-title" title={t('profile.account.title')} />
        <dl className="divide-y divide-ink-100">
          <InfoRow label={t('profile.account.email')}>{user.email}</InfoRow>
          <InfoRow label={t('profile.account.role')}>
            <Badge tone="brand">{t(`common:enum.Role.${user.role}`)}</Badge>
          </InfoRow>
          <InfoRow label={t('profile.account.memberSince')}>
            <DateText value={user.created_at} />
          </InfoRow>
          <InfoRow label={t('profile.account.lastLogin')}>
            <DateText
              value={user.last_login_at}
              format="datetime"
              fallback={t('profile.account.never')}
            />
          </InfoRow>
        </dl>
      </Card>
      {doctor ? (
        <Card as="section" aria-labelledby="doctor-title">
          <CardHeader titleId="doctor-title" title={t('profile.doctor.title')} />
          <dl className="divide-y divide-ink-100">
            <InfoRow label={t('profile.doctor.status')}>
              <VerificationBadge
                kind="doctor"
                status={doctor.verification_status}
                verifiedAt={doctor.verified_at}
              />
            </InfoRow>
            <InfoRow label={t('profile.doctor.specialty')}>
              {doctor.specialty_name ?? t('common:ui.notAvailable')}
            </InfoRow>
            <InfoRow label={t('profile.doctor.license')}>
              {doctor.license_number ?? t('common:ui.notAvailable')}
            </InfoRow>
            <InfoRow label={t('profile.doctor.center')}>
              {doctor.practice_center_name ?? t('common:ui.notAvailable')}
            </InfoRow>
          </dl>
          <Alert
            className="mt-4"
            variant={
              doctor.verification_status === 'verified'
                ? 'success'
                : doctor.verification_status === 'pending'
                  ? 'warning'
                  : 'danger'
            }
          >
            {t(`profile.doctor.${doctor.verification_status}`)}
          </Alert>
        </Card>
      ) : null}
    </div>
  );
}

function DetailsForm({ user }: { user: UserOut }) {
  const { t, i18n } = useTranslation('auth');
  const fieldError = useFieldError();
  const toast = useToast();
  const updateMe = useUpdateMe();
  const [formError, setFormError] = useState<string | null>(null);
  const isPatient = user.role === 'patient';
  const governorates = useGovernorates({ enabled: isPatient });

  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isDirty },
  } = useForm<DetailsInput, unknown, DetailsOutput>({
    resolver: zodResolver(detailsSchema),
    defaultValues: toDetailsValues(user),
  });

  const governorateOptions = useMemo(
    () =>
      (governorates.data ?? []).map((governorate) => ({
        value: governorate.name,
        label: i18n.language === 'ar' ? governorate.name_ar : governorate.name,
      })),
    [governorates.data, i18n.language],
  );

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    const payload: UserUpdate = {
      full_name: values.full_name,
      phone: values.phone || null,
      preferred_language: values.preferred_language,
    };
    if (isPatient) {
      payload.patient_profile = {
        birth_year: values.birth_year ? Number(values.birth_year) : null,
        governorate: values.governorate || null,
        city: values.city || null,
        accessibility_needs: values.accessibility_needs,
      };
    }
    updateMe.mutate(payload, {
      onSuccess: (updated) => {
        reset(toDetailsValues(updated));
        toast.success(t('profile.details.saved'));
        if (updated.preferred_language !== currentLanguage()) {
          void setLanguage(updated.preferred_language);
        }
      },
      onError: (error) => {
        const mapped = applyApiFieldErrors(error, setError, DETAIL_FIELDS, (field) =>
          field.replace(/^patient_profile\./, ''),
        );
        setFormError(mapped ? null : error.message);
      },
    });
  });

  return (
    <Card as="section" aria-labelledby="details-title">
      <CardHeader titleId="details-title" title={t('profile.details.title')} />
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-5">
        {formError ? (
          <Alert variant="danger" live>
            {formError}
          </Alert>
        ) : null}
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField
            label={t('profile.details.fullName')}
            required
            error={fieldError(errors.full_name?.message)}
            className="sm:col-span-2"
          >
            <Input autoComplete="name" {...register('full_name')} />
          </FormField>
          <FormField
            label={t('profile.details.phone')}
            optional
            error={fieldError(errors.phone?.message)}
          >
            <Input type="tel" autoComplete="tel" inputMode="tel" {...register('phone')} />
          </FormField>
          <FormField
            label={t('profile.details.language')}
            hint={t('profile.details.languageHint')}
            error={fieldError(errors.preferred_language?.message)}
          >
            <Select
              options={LANGUAGES.map((lng) => ({ value: lng, label: t(`common:language.${lng}`) }))}
              {...register('preferred_language')}
            />
          </FormField>
        </div>

        {isPatient ? (
          <div className="flex flex-col gap-5 border-t border-ink-100 pt-5">
            <h3 className="text-base font-semibold text-ink-900">
              {t('profile.details.patientSection')}
            </h3>
            <div className="grid gap-5 sm:grid-cols-3">
              <FormField
                label={t('profile.details.birthYear')}
                optional
                error={fieldError(errors.birth_year?.message, {
                  min: MIN_BIRTH_YEAR,
                  max: MAX_BIRTH_YEAR,
                })}
              >
                <Input inputMode="numeric" autoComplete="bday-year" {...register('birth_year')} />
              </FormField>
              <FormField
                label={t('profile.details.governorate')}
                optional
                error={fieldError(errors.governorate?.message)}
              >
                {governorates.isError ? (
                  <ErrorState
                    compact
                    error={governorates.error}
                    title={t('profile.details.governorateError')}
                    onRetry={() => void governorates.refetch()}
                    retrying={governorates.isFetching}
                  />
                ) : (
                  <Select
                    placeholder={
                      governorates.isPending
                        ? t('profile.details.governorateLoading')
                        : t('profile.details.governoratePlaceholder')
                    }
                    disabled={governorates.isPending}
                    options={governorateOptions}
                    {...register('governorate')}
                  />
                )}
              </FormField>
              <FormField
                label={t('profile.details.city')}
                optional
                error={fieldError(errors.city?.message)}
              >
                <Input autoComplete="address-level2" {...register('city')} />
              </FormField>
            </div>
            <Fieldset legend={t('profile.details.needs')} hint={t('profile.details.needsHint')}>
              <div className="grid gap-x-6 sm:grid-cols-2">
                {PREFERENCE_CODES.map((code) => (
                  <Checkbox
                    key={code}
                    value={code}
                    label={t(`common:enum.PreferenceCode.${code}`)}
                    {...register('accessibility_needs')}
                  />
                ))}
              </div>
            </Fieldset>
          </div>
        ) : null}

        <div className="flex justify-end">
          <Button type="submit" leftIcon={Save} loading={updateMe.isPending} disabled={!isDirty}>
            {t('profile.details.submit')}
          </Button>
        </div>
      </form>
    </Card>
  );
}

function PasswordForm() {
  const { t } = useTranslation('auth');
  const fieldError = useFieldError();
  const toast = useToast();
  const changePassword = useChangePassword();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors },
  } = useForm<PasswordInputValues, unknown, PasswordOutputValues>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { current_password: '', new_password: '', confirm: '' },
  });

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    changePassword.mutate(
      { current_password: values.current_password, new_password: values.new_password },
      {
        onSuccess: () => {
          reset();
          toast.success(t('profile.password.saved'));
        },
        onError: (error) => {
          if (error.code === 'invalid_current_password') {
            setError('current_password', { type: 'server', message: error.message });
            return;
          }
          const mapped = applyApiFieldErrors(error, setError, ['current_password', 'new_password']);
          setFormError(mapped ? null : error.message);
        },
      },
    );
  });

  return (
    <Card as="section" aria-labelledby="password-title">
      <CardHeader
        titleId="password-title"
        title={t('profile.password.title')}
        description={t('profile.password.description')}
      />
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-5">
        {formError ? (
          <Alert variant="danger" live>
            {formError}
          </Alert>
        ) : null}
        <FormField
          label={t('profile.password.current')}
          required
          error={fieldError(errors.current_password?.message)}
        >
          <PasswordInput autoComplete="current-password" {...register('current_password')} />
        </FormField>
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField
            label={t('profile.password.new')}
            hint={t('register.passwordHint')}
            required
            error={fieldError(errors.new_password?.message)}
          >
            <PasswordInput autoComplete="new-password" {...register('new_password')} />
          </FormField>
          <FormField
            label={t('profile.password.confirm')}
            required
            error={fieldError(errors.confirm?.message)}
          >
            <PasswordInput autoComplete="new-password" {...register('confirm')} />
          </FormField>
        </div>
        <div className="flex justify-end">
          <Button
            type="submit"
            variant="secondary"
            leftIcon={KeyRound}
            loading={changePassword.isPending}
          >
            {t('profile.password.submit')}
          </Button>
        </div>
      </form>
    </Card>
  );
}

function DeleteAccountCard({ user }: { user: UserOut }) {
  const { t } = useTranslation('auth');
  const toast = useToast();
  const navigate = useNavigate();
  const { logout } = useAuth();
  const deleteMe = useDeleteMe();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);

  const close = () => {
    setOpen(false);
    setPassword('');
    setError(null);
  };

  const confirm = () => {
    setError(null);
    deleteMe.mutate(
      { password },
      {
        onSuccess: () => {
          toast.success(t('profile.delete.done'));
          void navigate('/', { replace: true });
          void logout({ callServer: false, reason: 'deleted' });
        },
        onError: (mutationError) => setError(mutationError.message),
      },
    );
  };

  return (
    <Card as="section" aria-labelledby="delete-title" className="border-danger-100">
      <CardHeader
        titleId="delete-title"
        title={t('profile.delete.title')}
        description={
          user.role === 'patient'
            ? t('profile.delete.patientDescription')
            : t('profile.delete.caregiverDescription')
        }
      />
      <Button variant="danger" leftIcon={Trash} onClick={() => setOpen(true)}>
        {t('profile.delete.button')}
      </Button>
      <ConfirmDialog
        open={open}
        title={t('profile.delete.confirmTitle')}
        description={t('profile.delete.confirmDescription')}
        confirmLabel={t('profile.delete.confirm')}
        loading={deleteMe.isPending}
        confirmDisabled={password.length === 0}
        onCancel={close}
        onConfirm={confirm}
      >
        <div className="flex flex-col gap-4">
          {error ? (
            <Alert variant="danger" live>
              {error}
            </Alert>
          ) : null}
          <FormField label={t('profile.delete.password')} required>
            <PasswordInput
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </FormField>
        </div>
      </ConfirmDialog>
    </Card>
  );
}

/** Account page for every role (details, patient profile, password, account deletion). */
export default function ProfilePage() {
  const { t } = useTranslation('auth');
  const user = useCurrentUser();
  const canDelete = user.role === 'patient' || user.role === 'caregiver';
  return (
    <>
      <PageHeader title={t('profile.title')} description={t('profile.description')} />
      <div className="grid items-start gap-6 lg:grid-cols-3">
        <div className="flex flex-col gap-6 lg:col-span-2">
          <DetailsForm key={user.id} user={user} />
          <PasswordForm />
          {canDelete ? <DeleteAccountCard user={user} /> : null}
        </div>
        <AccountCard user={user} />
      </div>
    </>
  );
}
