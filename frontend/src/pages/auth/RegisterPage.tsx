import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import {
  CircleCheck,
  HeartHandshake,
  Stethoscope,
  UserPlus,
  UserRound,
  type LucideIcon,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router';
import { z } from 'zod';

import {
  Alert,
  applyApiFieldErrors,
  Button,
  Checkbox,
  cn,
  ErrorState,
  Fieldset,
  FormField,
  Input,
  PasswordInput,
  Select,
  useDocumentTitle,
  useToast,
} from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { homePathFor } from '@/contexts/roles';
import { currentLanguage } from '@/i18n';
import { useSpecialties } from '@/services/api/directory';
import type { RegisterIn, RegistrableRole, SpecialtyOut } from '@/types/api';

import { AuthFrame } from './AuthFrame';
import {
  emailField,
  fullNameField,
  newPasswordField,
  phoneField,
  useFieldError,
} from './validation';

const ROLE_CHOICES: { role: RegistrableRole; icon: LucideIcon }[] = [
  { role: 'patient', icon: UserRound },
  { role: 'caregiver', icon: HeartHandshake },
  { role: 'doctor', icon: Stethoscope },
];

const registerSchema = z
  .object({
    role: z.enum(['patient', 'caregiver', 'doctor']),
    full_name: fullNameField,
    email: emailField,
    phone: phoneField,
    password: newPasswordField,
    password_confirm: z.string(),
    specialty_code: z.string(),
    license_number: z.string().trim().max(64, 'validation.licenseMax'),
    acknowledge: z.boolean().refine((value) => value, 'validation.acknowledgeRequired'),
  })
  .superRefine((values, ctx) => {
    if (values.password_confirm !== values.password) {
      ctx.addIssue({
        code: 'custom',
        path: ['password_confirm'],
        message: 'validation.passwordMismatch',
      });
    }
    if (values.role === 'doctor' && !values.specialty_code) {
      ctx.addIssue({
        code: 'custom',
        path: ['specialty_code'],
        message: 'validation.specialtyRequired',
      });
    }
  });

type RegisterInput = z.input<typeof registerSchema>;
type RegisterOutput = z.output<typeof registerSchema>;

const SERVER_FIELDS = [
  'full_name',
  'email',
  'phone',
  'password',
  'specialty_code',
  'license_number',
] as const;

function specialtyName(specialty: SpecialtyOut, language: string): string {
  if (language === 'en') return specialty.name_en;
  if (language === 'ar') return specialty.name_ar;
  return specialty.name_fr;
}

export default function RegisterPage() {
  const { t, i18n } = useTranslation('auth');
  const fieldError = useFieldError();
  const { register: registerAccount } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [formError, setFormError] = useState<string | null>(null);
  useDocumentTitle(t('register.metaTitle'));

  const {
    register,
    handleSubmit,
    watch,
    setError,
    formState: { errors },
  } = useForm<RegisterInput, unknown, RegisterOutput>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      role: 'patient',
      full_name: '',
      email: '',
      phone: '',
      password: '',
      password_confirm: '',
      specialty_code: '',
      license_number: '',
      acknowledge: false,
    },
  });

  const role = watch('role');
  const specialties = useSpecialties({ enabled: role === 'doctor' });
  const specialtyOptions = useMemo(
    () =>
      (specialties.data ?? [])
        .map((specialty) => ({
          value: specialty.code,
          label: specialtyName(specialty, i18n.language),
        }))
        .sort((a, b) => a.label.localeCompare(b.label, i18n.language)),
    [specialties.data, i18n.language],
  );

  const mutation = useMutation({
    mutationFn: (input: RegisterIn) => registerAccount(input),
    onSuccess: (user) => {
      toast.show({
        tone: 'success',
        title: t('register.success', { name: user.full_name }),
        description: user.role === 'doctor' ? t('register.doctorPending') : undefined,
        duration: user.role === 'doctor' ? 8000 : undefined,
      });
      void navigate(homePathFor(user.role), { replace: true });
    },
    onError: (error) => {
      if (error.code === 'email_already_registered') {
        setError('email', { type: 'server', message: error.message });
        setFormError(null);
        return;
      }
      const mapped = applyApiFieldErrors(error, setError, SERVER_FIELDS);
      setFormError(mapped ? null : error.message);
    },
  });

  const onSubmit = handleSubmit((values) => {
    setFormError(null);
    const isDoctor = values.role === 'doctor';
    mutation.mutate({
      email: values.email,
      password: values.password,
      full_name: values.full_name,
      role: values.role,
      phone: values.phone || null,
      preferred_language: currentLanguage(),
      specialty_code: isDoctor ? values.specialty_code : null,
      license_number: isDoctor && values.license_number ? values.license_number : null,
    });
  });

  return (
    <AuthFrame
      wide
      title={t('register.title')}
      subtitle={t('register.subtitle')}
      footer={
        <>
          {t('register.haveAccount')}{' '}
          <Link
            to="/login"
            className="font-semibold text-brand-700 underline underline-offset-2 hover:text-brand-900"
          >
            {t('register.login')}
          </Link>
        </>
      }
    >
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-6">
        {formError ? (
          <Alert variant="danger" live title={t('register.errorTitle')}>
            {formError}
          </Alert>
        ) : null}

        <Fieldset legend={t('register.roleLegend')} required>
          <div className="grid gap-3 sm:grid-cols-3">
            {ROLE_CHOICES.map(({ role: choice, icon: Icon }) => (
              <label
                key={choice}
                className={cn(
                  'group relative flex cursor-pointer flex-col gap-2 rounded-xl border border-ink-300 bg-white p-4 transition-colors hover:border-ink-400',
                  'has-checked:border-brand-600 has-checked:bg-brand-50 has-checked:ring-1 has-checked:ring-brand-600',
                  'has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-brand-600',
                )}
              >
                <input type="radio" value={choice} className="sr-only" {...register('role')} />
                <span className="flex items-center gap-2">
                  <Icon aria-hidden className="size-5 text-brand-700" />
                  <span className="font-semibold text-ink-900">
                    {t(`register.roles.${choice}.title`)}
                  </span>
                  <CircleCheck
                    aria-hidden
                    className="ms-auto hidden size-5 text-brand-600 group-has-checked:block"
                  />
                </span>
                <span className="text-sm leading-relaxed text-ink-600">
                  {t(`register.roles.${choice}.description`)}
                </span>
              </label>
            ))}
          </div>
        </Fieldset>

        {role === 'doctor' ? (
          <div className="flex flex-col gap-5 rounded-xl border border-brand-100 bg-brand-50/60 p-4 sm:p-5">
            <Alert variant="info" title={t('register.doctorNoticeTitle')}>
              {t('register.doctorNotice')}
            </Alert>
            <div className="grid gap-5 sm:grid-cols-2">
              <FormField
                label={t('register.specialty')}
                required
                error={fieldError(errors.specialty_code?.message)}
              >
                {specialties.isError ? (
                  <ErrorState
                    compact
                    error={specialties.error}
                    title={t('register.specialtyError')}
                    onRetry={() => void specialties.refetch()}
                    retrying={specialties.isFetching}
                  />
                ) : (
                  <Select
                    placeholder={
                      specialties.isPending
                        ? t('register.specialtyLoading')
                        : t('register.specialtyPlaceholder')
                    }
                    disabled={specialties.isPending}
                    options={specialtyOptions}
                    {...register('specialty_code')}
                  />
                )}
              </FormField>
              <FormField
                label={t('register.license')}
                hint={t('register.licenseHint')}
                optional
                error={fieldError(errors.license_number?.message)}
              >
                <Input autoComplete="off" {...register('license_number')} />
              </FormField>
            </div>
          </div>
        ) : null}

        <div className="grid gap-5 sm:grid-cols-2">
          <FormField
            label={t('register.fullName')}
            hint={t('register.fullNameHint')}
            required
            error={fieldError(errors.full_name?.message)}
            className="sm:col-span-2"
          >
            <Input autoComplete="name" {...register('full_name')} />
          </FormField>
          <FormField label={t('register.email')} required error={fieldError(errors.email?.message)}>
            <Input type="email" autoComplete="email" inputMode="email" {...register('email')} />
          </FormField>
          <FormField
            label={t('register.phone')}
            hint={t('register.phoneHint')}
            optional
            error={fieldError(errors.phone?.message)}
          >
            <Input type="tel" autoComplete="tel" inputMode="tel" {...register('phone')} />
          </FormField>
          <FormField
            label={t('register.password')}
            hint={t('register.passwordHint')}
            required
            error={fieldError(errors.password?.message)}
          >
            <PasswordInput autoComplete="new-password" {...register('password')} />
          </FormField>
          <FormField
            label={t('register.passwordConfirm')}
            required
            error={fieldError(errors.password_confirm?.message)}
          >
            <PasswordInput autoComplete="new-password" {...register('password_confirm')} />
          </FormField>
        </div>

        <Checkbox
          label={t('register.acknowledge')}
          error={fieldError(errors.acknowledge?.message)}
          {...register('acknowledge')}
        />

        <Button type="submit" size="lg" fullWidth leftIcon={UserPlus} loading={mutation.isPending}>
          {t('register.submit')}
        </Button>
      </form>
    </AuthFrame>
  );
}
