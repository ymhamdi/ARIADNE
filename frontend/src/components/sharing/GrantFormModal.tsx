import { zodResolver } from '@hookform/resolvers/zod';
import { Info, ShieldCheck, Stethoscope, UserRound } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useForm } from 'react-hook-form';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

import { todayInTunis, toDateTimeInput } from '@/components/care/careUtils';
import {
  Alert,
  applyApiFieldErrors,
  Badge,
  Button,
  Checkbox,
  DateText,
  ErrorState,
  Fieldset,
  FormField,
  Input,
  Modal,
  Spinner,
  Switch,
  Textarea,
  VerificationBadge,
  cn,
  useToast,
} from '@/components/ui';
import { useDocuments } from '@/services/api/documents';
import { usePreparations } from '@/services/api/preparations';
import {
  DOCTOR_SEARCH_MIN_LENGTH,
  useCreateGrant,
  useDoctorSearch,
  useUpdateGrant,
} from '@/services/api/sharing';
import type { DoctorSearchItem, GrantOut, GrantUpdate } from '@/types/api';

import { useDebouncedValue } from './useDebouncedValue';

function makeSchema(mode: 'create' | 'edit', today: string) {
  return z
    .object({
      grantee_type: z.enum(['doctor', 'caregiver']),
      doctor_id: z.number().nullable(),
      caregiver_email: z.string().trim(),
      document_ids: z.array(z.number()),
      preparation_ids: z.array(z.number()),
      share_followup: z.boolean(),
      can_download: z.boolean(),
      can_add_careplan: z.boolean(),
      expires_on: z.string(),
      purpose: z.string().trim().max(300, 'validation.purposeMax'),
    })
    .superRefine((v, ctx) => {
      if (mode === 'create' && v.grantee_type === 'doctor' && v.doctor_id === null) {
        ctx.addIssue({ code: 'custom', path: ['doctor_id'], message: 'validation.doctorRequired' });
      }
      if (mode === 'create' && v.grantee_type === 'caregiver') {
        const message = !v.caregiver_email
          ? 'validation.emailRequired'
          : z.email().safeParse(v.caregiver_email).success
            ? null
            : 'validation.emailInvalid';
        if (message) ctx.addIssue({ code: 'custom', path: ['caregiver_email'], message });
      }
      if (!v.document_ids.length && !v.preparation_ids.length && !v.share_followup) {
        ctx.addIssue({
          code: 'custom',
          path: ['document_ids'],
          message: 'validation.nothingShared',
        });
      }
      if (v.expires_on && v.expires_on < today) {
        ctx.addIssue({ code: 'custom', path: ['expires_on'], message: 'validation.expiryPast' });
      }
    });
}
type Values = z.infer<ReturnType<typeof makeSchema>>;
const FIELDS = [
  'doctor_id',
  'caregiver_email',
  'document_ids',
  'expires_on',
  'purpose',
  'can_add_careplan',
] as const;
const SERVER_FIELDS: Record<string, string> = {
  grantee_id: 'doctor_id',
  grantee_email: 'caregiver_email',
  expires_at: 'expires_on',
  preparation_ids: 'document_ids',
  share_followup: 'document_ids',
};

/** End of the chosen day, Tunisia time (the API reads naive datetimes as Africa/Tunis). */
function expiryPayload(day: string): string | null {
  return day ? `${day}T23:59:59` : null;
}

function DoctorPicker({
  selected,
  onSelect,
  error,
}: {
  selected: DoctorSearchItem | null;
  onSelect: (doctor: DoctorSearchItem) => void;
  error?: string;
}) {
  const { t } = useTranslation('sharing');
  const [query, setQuery] = useState('');
  const term = useDebouncedValue(query.trim());
  const search = useDoctorSearch(term);

  return (
    <div className="flex flex-col gap-3">
      <FormField label={t('form.doctorSearch')} hint={t('form.doctorSearchHint')} error={error}>
        <Input
          type="search"
          autoComplete="off"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </FormField>
      {selected ? (
        <p className="flex flex-wrap items-center gap-2 text-sm text-ink-800" aria-live="polite">
          <span className="font-medium">{t('form.selected')}</span> {selected.full_name}
          <VerificationBadge kind="doctor" status="verified" size="sm" />
        </p>
      ) : null}
      {term.length < DOCTOR_SEARCH_MIN_LENGTH ? null : search.isPending ? (
        <p className="flex items-center gap-2 text-sm text-ink-600">
          <Spinner /> {t('form.searching')}
        </p>
      ) : search.isError ? (
        <ErrorState compact error={search.error} onRetry={() => void search.refetch()} />
      ) : search.data.length === 0 ? (
        <p className="text-sm text-ink-600" role="status">
          {t('form.noDoctor')}
        </p>
      ) : (
        <fieldset className="flex flex-col gap-2">
          <legend className="sr-only">{t('form.doctorResults')}</legend>
          {search.data.map((doctor) => (
            <label
              key={doctor.id}
              className={cn(
                'flex min-h-11 cursor-pointer items-center gap-3 rounded-lg border p-3',
                selected?.id === doctor.id
                  ? 'border-brand-600 bg-brand-50'
                  : 'border-ink-200 hover:bg-ink-50',
              )}
            >
              <input
                type="radio"
                name="grant-doctor"
                className="size-5 shrink-0 accent-brand-600"
                checked={selected?.id === doctor.id}
                onChange={() => onSelect(doctor)}
              />
              <span className="min-w-0 flex-1">
                <span className="block font-semibold text-ink-900">{doctor.full_name}</span>
                <span className="block text-sm text-ink-600">
                  {[doctor.specialty_name, doctor.practice_center_name]
                    .filter(Boolean)
                    .join(' · ') || t('form.noSpecialty')}
                </span>
              </span>
            </label>
          ))}
        </fieldset>
      )}
    </div>
  );
}

export interface GrantFormModalProps {
  /** null = new grant. */
  grant: GrantOut | null;
  onClose: () => void;
}

/**
 * Consent form: who (verified doctor or caregiver), what (documents, ready preparations,
 * follow-up), which permissions and until when — then a summary the patient confirms.
 */
export function GrantFormModal({ grant, onClose }: GrantFormModalProps) {
  const { t } = useTranslation('sharing');
  const toast = useToast();
  const mode = grant ? 'edit' : 'create';
  const today = todayInTunis();
  const schema = useMemo(() => makeSchema(mode, today), [mode, today]);
  const documents = useDocuments();
  const preparations = usePreparations();
  const create = useCreateGrant();
  const update = useUpdateGrant();
  const [review, setReview] = useState<Values | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [doctor, setDoctor] = useState<DoctorSearchItem | null>(null);

  const defaults = useMemo<Values>(
    () => ({
      grantee_type: grant?.grantee.role ?? 'doctor',
      doctor_id: grant?.grantee.role === 'doctor' ? grant.grantee.id : null,
      caregiver_email: '',
      document_ids: grant?.documents.map((d) => d.id) ?? [],
      preparation_ids: grant?.preparations.map((p) => p.id) ?? [],
      share_followup: grant?.share_followup ?? false,
      can_download: grant?.can_download ?? false,
      can_add_careplan: grant?.can_add_careplan ?? false,
      expires_on: grant?.expires_at ? toDateTimeInput(grant.expires_at).slice(0, 10) : '',
      purpose: grant?.purpose ?? '',
    }),
    [grant],
  );
  const {
    register,
    handleSubmit,
    watch,
    setValue,
    setError,
    formState: { errors, isSubmitted },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: defaults });
  const fe = (message?: string) => (message ? t(message) : undefined);

  const granteeType = watch('grantee_type');
  const documentIds = watch('document_ids');
  const preparationIds = watch('preparation_ids');
  const readyPreparations = (preparations.data ?? []).filter((p) => p.status === 'ready');
  const draftCount = (preparations.data ?? []).length - readyPreparations.length;

  const toggle = (field: 'document_ids' | 'preparation_ids', id: number) => {
    const current = field === 'document_ids' ? documentIds : preparationIds;
    const next = current.includes(id) ? current.filter((x) => x !== id) : [...current, id];
    setValue(field, next, { shouldDirty: true, shouldValidate: isSubmitted });
  };

  const granteeName =
    grant?.grantee.full_name ??
    (granteeType === 'doctor' ? (doctor?.full_name ?? '') : watch('caregiver_email'));

  const goToReview = handleSubmit((values) => {
    setFormError(null);
    setReview(values);
  });

  const confirm = () => {
    if (!review) return;
    const isDoctor = review.grantee_type === 'doctor';
    const onError = (error: Error) => {
      setReview(null);
      const mapped = applyApiFieldErrors(
        error,
        setError,
        FIELDS,
        (field) => SERVER_FIELDS[field] ?? field,
      );
      setFormError(mapped ? null : error.message);
    };
    if (grant) {
      const input: GrantUpdate = {
        document_ids: review.document_ids,
        preparation_ids: review.preparation_ids,
        share_followup: review.share_followup,
        can_download: review.can_download,
        can_add_careplan: isDoctor && review.can_add_careplan,
      };
      if (review.expires_on !== defaults.expires_on)
        input.expires_at = expiryPayload(review.expires_on);
      if (review.purpose !== defaults.purpose) input.purpose = review.purpose || null;
      update.mutate(
        { id: grant.id, input },
        {
          onSuccess: () => {
            toast.success(t('form.updated', { name: grant.grantee.full_name }));
            onClose();
          },
          onError,
        },
      );
      return;
    }
    create.mutate(
      {
        grantee_id: isDoctor ? review.doctor_id : null,
        grantee_email: isDoctor ? null : review.caregiver_email,
        document_ids: review.document_ids,
        preparation_ids: review.preparation_ids,
        share_followup: review.share_followup,
        can_download: review.can_download,
        can_add_careplan: isDoctor && review.can_add_careplan,
        expires_at: expiryPayload(review.expires_on),
        purpose: review.purpose || null,
      },
      {
        onSuccess: (created) => {
          toast.success(t('form.created', { name: created.grantee.full_name }));
          onClose();
        },
        onError,
      },
    );
  };

  const selectedDocuments = (documents.data ?? []).filter((d) =>
    review?.document_ids.includes(d.id),
  );
  const selectedPreparations = readyPreparations.filter((p) =>
    review?.preparation_ids.includes(p.id),
  );

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title={grant ? t('form.editTitle', { name: grant.grantee.full_name }) : t('form.createTitle')}
      description={review ? t('form.reviewIntro') : t('form.intro')}
      onSubmit={(event) => {
        if (review) {
          event.preventDefault();
          confirm();
        } else {
          void goToReview(event);
        }
      }}
      footer={
        review ? (
          <>
            <Button variant="secondary" onClick={() => setReview(null)}>
              {t('form.back')}
            </Button>
            <Button
              type="submit"
              leftIcon={ShieldCheck}
              loading={create.isPending || update.isPending}
            >
              {t('form.confirm')}
            </Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose}>
              {t('common:actions.cancel')}
            </Button>
            <Button type="submit">{t('form.review')}</Button>
          </>
        )
      }
    >
      {review ? (
        <div className="flex flex-col gap-4" aria-live="polite">
          <dl className="grid gap-3 rounded-xl border border-brand-100 bg-brand-50 p-4 text-sm">
            <div>
              <dt className="font-medium text-ink-600">{t('summary.who')}</dt>
              <dd className="font-semibold text-ink-900">
                {granteeName} · {t(`common:enum.Role.${review.grantee_type}`)}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('summary.documents')}</dt>
              <dd className="text-ink-900">
                {selectedDocuments.length
                  ? selectedDocuments.map((d) => d.title).join(', ')
                  : t('summary.none')}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('summary.preparations')}</dt>
              <dd className="text-ink-900">
                {selectedPreparations.length
                  ? selectedPreparations.map((p) => p.title).join(', ')
                  : t('summary.none')}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('summary.permissions')}</dt>
              <dd>
                <ul className="list-disc ps-5 text-ink-900">
                  <li>{t(review.share_followup ? 'summary.followupYes' : 'summary.followupNo')}</li>
                  <li>{t(review.can_download ? 'summary.downloadYes' : 'summary.downloadNo')}</li>
                  {review.grantee_type === 'doctor' ? (
                    <li>
                      {t(review.can_add_careplan ? 'summary.careplanYes' : 'summary.careplanNo')}
                    </li>
                  ) : null}
                </ul>
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('summary.until')}</dt>
              <dd className="text-ink-900">
                {review.expires_on ? (
                  <DateText value={review.expires_on} format="date" />
                ) : (
                  t('summary.noExpiry')
                )}
              </dd>
            </div>
            {review.purpose ? (
              <div>
                <dt className="font-medium text-ink-600">{t('form.purpose')}</dt>
                <dd className="text-ink-900">{review.purpose}</dd>
              </div>
            ) : null}
          </dl>
          <Alert variant="info">{t('summary.revocable')}</Alert>
        </div>
      ) : null}
      <div hidden={review !== null} className="flex flex-col gap-6">
        {formError ? (
          <Alert variant="danger" live>
            {formError}
          </Alert>
        ) : null}

        {grant ? null : (
          <section aria-labelledby="grant-who" className="flex flex-col gap-3">
            <h3 id="grant-who" className="text-base font-semibold text-ink-900">
              {t('form.whoTitle')}
            </h3>
            <Fieldset legend={t('form.granteeType')} legendHidden>
              <div className="grid gap-2 sm:grid-cols-2">
                {(['doctor', 'caregiver'] as const).map((type) => (
                  <label
                    key={type}
                    className={cn(
                      'flex min-h-11 cursor-pointer items-start gap-3 rounded-lg border p-3',
                      granteeType === type ? 'border-brand-600 bg-brand-50' : 'border-ink-200',
                    )}
                  >
                    <input
                      type="radio"
                      value={type}
                      className="mt-0.5 size-5 shrink-0 accent-brand-600"
                      {...register('grantee_type')}
                    />
                    <span>
                      <span className="flex items-center gap-1.5 font-semibold text-ink-900">
                        {type === 'doctor' ? (
                          <Stethoscope aria-hidden className="size-4" />
                        ) : (
                          <UserRound aria-hidden className="size-4" />
                        )}
                        {t(`form.type.${type}`)}
                      </span>
                      <span className="block text-sm text-ink-600">
                        {t(`form.typeHint.${type}`)}
                      </span>
                    </span>
                  </label>
                ))}
              </div>
            </Fieldset>
            {granteeType === 'doctor' ? (
              <DoctorPicker
                selected={doctor}
                error={fe(errors.doctor_id?.message)}
                onSelect={(picked) => {
                  setDoctor(picked);
                  setValue('doctor_id', picked.id, { shouldValidate: isSubmitted });
                }}
              />
            ) : (
              <FormField
                label={t('form.caregiverEmail')}
                hint={t('form.caregiverEmailHint')}
                required
                error={fe(errors.caregiver_email?.message)}
              >
                <Input type="email" autoComplete="off" {...register('caregiver_email')} />
              </FormField>
            )}
          </section>
        )}

        <section aria-labelledby="grant-what" className="flex flex-col gap-4">
          <h3 id="grant-what" className="text-base font-semibold text-ink-900">
            {t('form.whatTitle')}
          </h3>
          {errors.document_ids?.message ? (
            <Alert variant="danger" live>
              {t(errors.document_ids.message)}
            </Alert>
          ) : null}
          <Fieldset legend={t('form.documents')} hint={t('form.documentsHint')}>
            {documents.isPending ? (
              <Spinner />
            ) : documents.isError ? (
              <ErrorState
                compact
                error={documents.error}
                onRetry={() => void documents.refetch()}
              />
            ) : documents.data.length === 0 ? (
              <p className="text-sm text-ink-600">{t('form.noDocuments')}</p>
            ) : (
              documents.data.map((d) => (
                <Checkbox
                  key={d.id}
                  label={d.title}
                  description={t(`common:enum.DocumentCategory.${d.category}`)}
                  checked={documentIds.includes(d.id)}
                  onChange={() => toggle('document_ids', d.id)}
                />
              ))
            )}
          </Fieldset>
          <Fieldset legend={t('form.preparations')} hint={t('form.preparationsHint')}>
            {preparations.isPending ? (
              <Spinner />
            ) : preparations.isError ? (
              <ErrorState
                compact
                error={preparations.error}
                onRetry={() => void preparations.refetch()}
              />
            ) : readyPreparations.length === 0 ? (
              <p className="text-sm text-ink-600">{t('form.noPreparations')}</p>
            ) : (
              readyPreparations.map((p) => (
                <Checkbox
                  key={p.id}
                  label={p.title}
                  checked={preparationIds.includes(p.id)}
                  onChange={() => toggle('preparation_ids', p.id)}
                />
              ))
            )}
            {draftCount > 0 ? (
              <p className="text-sm text-ink-600">
                {t('form.draftsExcluded', { count: draftCount })}
              </p>
            ) : null}
          </Fieldset>
          <Switch
            label={t('form.shareFollowup')}
            description={t('form.shareFollowupHint')}
            {...register('share_followup')}
          />
        </section>

        <section aria-labelledby="grant-rights" className="flex flex-col gap-4">
          <h3 id="grant-rights" className="text-base font-semibold text-ink-900">
            {t('form.rightsTitle')}
          </h3>
          <Switch
            label={t('form.canDownload')}
            description={t('form.canDownloadHint')}
            {...register('can_download')}
          />
          {granteeType === 'doctor' ? (
            <Switch
              label={t('form.canAddCareplan')}
              description={t('form.canAddCareplanHint')}
              {...register('can_add_careplan')}
            />
          ) : (
            <p className="text-sm text-ink-600">{t('form.caregiverNoCareplan')}</p>
          )}
          {errors.can_add_careplan?.message ? (
            <Alert variant="danger">{fe(errors.can_add_careplan.message)}</Alert>
          ) : null}
        </section>

        <section aria-labelledby="grant-when" className="grid gap-4 sm:grid-cols-2">
          <h3 id="grant-when" className="text-base font-semibold text-ink-900 sm:col-span-2">
            {t('form.whenTitle')}
          </h3>
          <FormField
            label={t('form.expiresOn')}
            hint={t('form.expiresOnHint')}
            optional
            error={fe(errors.expires_on?.message)}
          >
            <Input type="date" min={today} {...register('expires_on')} />
          </FormField>
          <FormField
            label={t('form.purpose')}
            hint={t('form.purposeHint')}
            optional
            error={fe(errors.purpose?.message)}
            className="sm:col-span-2"
          >
            <Textarea rows={2} {...register('purpose')} />
          </FormField>
        </section>
        {grant ? (
          <p className="flex flex-wrap items-center gap-2 text-sm text-ink-600">
            <Badge tone="success">{t('common:enum.GrantStatus.active')}</Badge>
            {t('form.editNotice')}
          </p>
        ) : null}
        <p className="flex items-center gap-2 text-sm text-ink-600">
          <Info aria-hidden className="size-4 shrink-0" />
          {t('form.reviewHint')}
        </p>
      </div>
    </Modal>
  );
}
