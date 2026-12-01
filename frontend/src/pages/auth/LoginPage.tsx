import { zodResolver } from '@hookform/resolvers/zod';
import { useMutation } from '@tanstack/react-query';
import { LogIn } from 'lucide-react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { z } from 'zod';

import { useAfterLoginPath } from '@/components/layout/GuestOnly';
import {
  Alert,
  Button,
  FormField,
  Input,
  PasswordInput,
  useDocumentTitle,
  useToast,
} from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { homePathFor } from '@/contexts/roles';

import { DemoAccountsCard, showDemoAccounts } from '../public/DemoAccountsCard';
import { AuthFrame } from './AuthFrame';
import { emailField, useFieldError } from './validation';

const loginSchema = z.object({
  email: emailField,
  password: z.string().min(1, 'validation.passwordRequired'),
});

type LoginInput = z.input<typeof loginSchema>;
type LoginOutput = z.output<typeof loginSchema>;

export default function LoginPage() {
  const { t } = useTranslation('auth');
  const fieldError = useFieldError();
  const { login, logoutReason } = useAuth();
  const navigate = useNavigate();
  const afterLogin = useAfterLoginPath();
  const [searchParams] = useSearchParams();
  const toast = useToast();
  useDocumentTitle(t('login.metaTitle'));

  const {
    register,
    handleSubmit,
    setValue,
    setFocus,
    formState: { errors },
  } = useForm<LoginInput, unknown, LoginOutput>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: searchParams.get('email') ?? '', password: '' },
  });

  const mutation = useMutation({
    mutationFn: (credentials: LoginOutput) => login(credentials),
    onSuccess: (user) => {
      toast.success(t('login.welcomeBack', { name: user.full_name }));
      void navigate(afterLogin(homePathFor(user.role)), { replace: true });
    },
  });

  const onSubmit = handleSubmit((values) => mutation.mutate(values));

  return (
    <AuthFrame
      title={t('login.title')}
      subtitle={t('login.subtitle')}
      footer={
        <>
          {t('login.noAccount')}{' '}
          <Link
            to="/register"
            className="font-semibold text-brand-700 underline underline-offset-2 hover:text-brand-900"
          >
            {t('login.createAccount')}
          </Link>
        </>
      }
      aside={
        showDemoAccounts() ? (
          <DemoAccountsCard
            onUse={(email) => {
              setValue('email', email, { shouldDirty: true });
              setFocus('password');
            }}
          />
        ) : null
      }
    >
      <form noValidate onSubmit={onSubmit} className="flex flex-col gap-5">
        {logoutReason === 'expired' && !mutation.isError ? (
          <Alert variant="warning" live>
            {t('login.sessionExpired')}
          </Alert>
        ) : null}
        {mutation.isError ? (
          <Alert variant="danger" live title={t('login.errorTitle')}>
            {mutation.error.message}
          </Alert>
        ) : null}
        <FormField label={t('login.email')} required error={fieldError(errors.email?.message)}>
          <Input type="email" autoComplete="email" inputMode="email" {...register('email')} />
        </FormField>
        <FormField
          label={t('login.password')}
          required
          error={fieldError(errors.password?.message)}
        >
          <PasswordInput autoComplete="current-password" {...register('password')} />
        </FormField>
        <Button type="submit" size="lg" fullWidth leftIcon={LogIn} loading={mutation.isPending}>
          {t('login.submit')}
        </Button>
      </form>
    </AuthFrame>
  );
}
