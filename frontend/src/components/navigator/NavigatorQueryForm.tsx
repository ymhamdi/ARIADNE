import { zodResolver } from '@hookform/resolvers/zod';
import { LockKeyhole, Sparkles } from 'lucide-react';
import { useId } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import { Button, FormField, Textarea } from '@/components/ui';

const schema = z.object({
  query: z.string().trim().min(3, 'validation.queryMin').max(500, 'validation.queryMax'),
});
type QueryInput = z.input<typeof schema>;
type QueryOutput = z.output<typeof schema>;

const EXAMPLE_KEYS = ['query.example1', 'query.example2', 'query.example3', 'query.example4'];

export interface NavigatorQueryFormProps {
  onSearch: (query: string) => void;
  pending: boolean;
}

/** Free-text request (AI mode). Example chips fill the field and run the search. */
export function NavigatorQueryForm({ onSearch, pending }: NavigatorQueryFormProps) {
  const { t } = useTranslation('navigator');
  const examplesId = useId();
  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<QueryInput, unknown, QueryOutput>({
    resolver: zodResolver(schema),
    defaultValues: { query: '' },
  });
  const error = errors.query?.message;

  return (
    <form
      noValidate
      onSubmit={handleSubmit(({ query }) => onSearch(query))}
      className="flex flex-col gap-4"
    >
      <FormField
        label={t('query.label')}
        hint={t('query.hint')}
        required
        error={error ? t(error) : null}
      >
        <Textarea
          rows={3}
          maxLength={500}
          placeholder={t('query.placeholder')}
          {...register('query')}
        />
      </FormField>
      <div>
        <p id={examplesId} className="text-sm font-medium text-ink-700">
          {t('query.examplesLabel')}
        </p>
        <ul aria-labelledby={examplesId} className="mt-2 flex flex-wrap gap-2">
          {EXAMPLE_KEYS.map((key) => {
            const example = t(key);
            return (
              <li key={key}>
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => {
                    setValue('query', example, { shouldValidate: true });
                    onSearch(example);
                  }}
                  className="inline-flex min-h-11 items-center rounded-full border border-brand-200 bg-brand-50 px-3.5 py-2 text-start text-sm text-brand-800 transition-colors hover:bg-brand-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {example}
                </button>
              </li>
            );
          })}
        </ul>
      </div>
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="flex items-start gap-1.5 text-xs text-ink-600">
          <LockKeyhole aria-hidden className="mt-0.5 size-3.5 shrink-0" />
          {t('query.privacy')}
        </p>
        <Button type="submit" leftIcon={Sparkles} loading={pending} className="sm:shrink-0">
          {t('query.submit')}
        </Button>
      </div>
    </form>
  );
}
