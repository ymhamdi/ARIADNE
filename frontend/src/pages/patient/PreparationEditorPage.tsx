import { ClipboardList, ListChecks, Sparkles, Trash } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router';

import { AIErrorAlert } from '@/components/navigator/AIErrorAlert';
import { getAIFailureCode } from '@/components/navigator/aiErrors';
import {
  PreparationInputsForm,
  type InputsIntent,
  type InputsSubmission,
} from '@/components/preparations/PreparationInputsForm';
import { PreparationReview } from '@/components/preparations/PreparationReview';
import {
  allItems,
  contentFromInputs,
  hasAnyInput,
  type ManualContentLabels,
} from '@/components/preparations/prepContent';
import {
  Alert,
  Badge,
  Button,
  Card,
  cn,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  formatDate,
  LoadingState,
  PageHeader,
  useToast,
} from '@/components/ui';
import { useConsultations } from '@/services/api/care';
import { useDocuments } from '@/services/api/documents';
import {
  useCreatePreparation,
  useDeletePreparation,
  useGeneratePreparation,
  usePreparation,
  useUpdatePreparation,
} from '@/services/api/preparations';
import { toApiError } from '@/services/http';
import type { PreparationContent, PreparationOut } from '@/types/api';

export default function PreparationEditorPage() {
  const { t } = useTranslation('preparations');
  const { preparationId } = useParams();
  const id = preparationId === undefined ? undefined : Number(preparationId);
  const invalid = id !== undefined && !(Number.isInteger(id) && id > 0);
  const preparation = usePreparation(invalid ? undefined : id);

  if (id === undefined) return <PreparationEditor />;
  if (invalid || preparation.isError) {
    const notFound = invalid || toApiError(preparation.error).status === 404;
    return (
      <>
        <PageHeader
          title={t('editor.notFoundTitle')}
          back={{ to: '/patient/preparations', label: t('editor.back') }}
        />
        <ErrorState
          error={notFound ? undefined : preparation.error}
          title={notFound ? t('editor.notFoundTitle') : undefined}
          description={notFound ? t('editor.notFoundDescription') : undefined}
          onRetry={notFound ? undefined : () => void preparation.refetch()}
          retrying={preparation.isFetching}
        />
      </>
    );
  }
  if (preparation.isPending) return <LoadingState />;
  return <PreparationEditor key={preparation.data.id} preparation={preparation.data} />;
}

type Step = 'inputs' | 'review';
type Confirm =
  { kind: 'generate' } | { kind: 'manual'; content: PreparationContent } | { kind: 'delete' };

function PreparationEditor({ preparation }: { preparation?: PreparationOut }) {
  const { t, i18n } = useTranslation('preparations');
  const toast = useToast();
  const navigate = useNavigate();
  const create = useCreatePreparation();
  const saveInputs = useUpdatePreparation();
  const saveContent = useUpdatePreparation();
  const saveStatus = useUpdatePreparation();
  const generate = useGeneratePreparation();
  const remove = useDeletePreparation();
  const documents = useDocuments();
  const consultations = useConsultations();
  const [step, setStep] = useState<Step>(preparation?.content ? 'review' : 'inputs');
  const [savingIntent, setSavingIntent] = useState<InputsIntent | null>(null);
  const [confirm, setConfirm] = useState<Confirm | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [inputsError, setInputsError] = useState<unknown>(null);

  // Working copy of the reviewed content; reset whenever the saved content changes.
  const serverContent = preparation?.content ?? null;
  const serverKey = JSON.stringify(serverContent);
  const [draftState, setDraftState] = useState<{
    base: string;
    content: PreparationContent;
  } | null>(null);
  const draft = draftState && draftState.base === serverKey ? draftState.content : serverContent;
  const dirty = draft !== null && JSON.stringify(draft) !== serverKey;

  const date = (value: string) => formatDate(value, 'date', i18n.language);
  const manualLabels: ManualContentLabels = {
    symptom: (symptom) =>
      [
        symptom.text,
        symptom.started_on ? t('manual.since', { date: date(symptom.started_on) }) : null,
        symptom.notes,
      ]
        .filter(Boolean)
        .join(' — '),
    document: (document) =>
      t('manual.document', {
        title: document.title,
        category: t(`common:enum.DocumentCategory.${document.category}`),
      }),
    consultation: (consultation) => {
      const who =
        consultation.doctor_name ?? consultation.provider_name ?? t('inputs.unknownProvider');
      return consultation.reason
        ? t('manual.consultationReason', {
            date: date(consultation.consulted_at),
            who,
            reason: consultation.reason,
          })
        : t('manual.consultation', { date: date(consultation.consulted_at), who });
    },
  };

  const resetFeedback = () => {
    setNotice(null);
    setInputsError(null);
    generate.reset();
  };

  const runGenerate = (id: number, overwrite: boolean) =>
    generate.mutate(
      { id, overwrite },
      {
        onSuccess: () => {
          toast.success(t('generate.done'));
          setStep('review');
        },
      },
    );

  const applyManual = (id: number, content: PreparationContent) =>
    saveContent.mutate(
      { id, input: { content } },
      {
        onSuccess: () => {
          toast.success(t('generate.manualDone'));
          setStep('review');
        },
        onError: (error) => setInputsError(error),
      },
    );

  const organiseManually = (saved: PreparationOut) => {
    if (!hasAnyInput(saved.inputs)) {
      setNotice(t('generate.inputsEmpty'));
      return;
    }
    const reserved = new Set(
      [...allItems(saved.content), ...allItems(saved.ai_draft)].map((item) => item.id),
    );
    const content = contentFromInputs(
      saved.inputs,
      documents.data ?? [],
      consultations.data ?? [],
      manualLabels,
      reserved,
    );
    if (saved.content) setConfirm({ kind: 'manual', content });
    else applyManual(saved.id, content);
  };

  const submitInputs = async (
    { title, inputs }: InputsSubmission,
    intent: InputsIntent,
  ): Promise<boolean> => {
    resetFeedback();
    setSavingIntent(intent);
    try {
      if (!preparation) {
        const created = await create.mutateAsync({ title, inputs });
        toast.success(t('inputs.saved'));
        navigate(`/patient/preparations/${created.id}`, { replace: true });
        return true;
      }
      const saved = await saveInputs.mutateAsync({ id: preparation.id, input: { title, inputs } });
      if (intent === 'save') toast.success(t('inputs.saved'));
      else if (intent === 'generate') {
        if (saved.content) setConfirm({ kind: 'generate' });
        else runGenerate(saved.id, false);
      } else organiseManually(saved);
      return true;
    } catch (error) {
      setInputsError(error);
      return false;
    } finally {
      setSavingIntent(null);
    }
  };

  const busy: InputsIntent | null =
    savingIntent ?? (generate.isPending ? 'generate' : saveContent.isPending ? 'manual' : null);

  const changeStatus = (status: 'draft' | 'ready') => {
    if (!preparation) return;
    saveStatus.mutate(
      { id: preparation.id, input: dirty && draft ? { content: draft, status } : { status } },
      {
        onSuccess: () =>
          toast.success(status === 'ready' ? t('review.readyDone') : t('review.backToDraftDone')),
        onError: (error) => toast.error(toApiError(error).message),
      },
    );
  };

  const saveReview = () => {
    if (!preparation || !draft) return;
    saveContent.mutate(
      { id: preparation.id, input: { content: draft } },
      {
        onSuccess: () => toast.success(t('review.saved')),
        onError: (error) => toast.error(toApiError(error).message),
      },
    );
  };

  const aiFailure = generate.isError ? getAIFailureCode(generate.error) : null;

  return (
    <>
      <PageHeader
        title={preparation?.title ?? t('editor.newTitle')}
        back={{ to: '/patient/preparations', label: t('editor.back') }}
        eyebrow={
          preparation ? (
            <Badge tone={preparation.status === 'ready' ? 'success' : 'neutral'}>
              {t(`common:enum.PreparationStatus.${preparation.status}`)}
            </Badge>
          ) : undefined
        }
        actions={
          preparation ? (
            <Button
              variant="danger"
              leftIcon={Trash}
              onClick={() => setConfirm({ kind: 'delete' })}
            >
              {t('editor.delete')}
            </Button>
          ) : undefined
        }
      />

      {preparation ? (
        <nav aria-label={t('editor.steps')} className="mb-5">
          <ol className="grid grid-cols-2 gap-1 rounded-xl bg-ink-100 p-1">
            {(['inputs', 'review'] as const).map((value) => (
              <li key={value}>
                <button
                  type="button"
                  aria-current={step === value ? 'step' : undefined}
                  onClick={() => setStep(value)}
                  className={cn(
                    'min-h-11 w-full rounded-lg px-3 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600',
                    step === value
                      ? 'bg-white text-brand-900 shadow-xs'
                      : 'text-ink-700 hover:bg-white/70',
                  )}
                >
                  {value === 'inputs' ? t('editor.step1') : t('editor.step2')}
                </button>
              </li>
            ))}
          </ol>
        </nav>
      ) : null}

      <div hidden={step !== 'inputs'}>
        <div className="flex flex-col gap-4">
          {preparation ? (
            <Alert variant="info" icon={Sparkles} title={t('generate.title')}>
              {t('generate.intro')}
            </Alert>
          ) : null}
          <PreparationInputsForm preparation={preparation} onSubmit={submitInputs} busy={busy} />
          <div aria-live="polite" className="flex flex-col gap-3">
            {generate.isPending ? (
              <Card>
                <LoadingState label={t('generate.generating')} />
              </Card>
            ) : null}
            {aiFailure && preparation ? (
              <AIErrorAlert
                error={generate.error}
                actions={
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={ListChecks}
                    onClick={() => organiseManually(preparation)}
                  >
                    {t('generate.manual')}
                  </Button>
                }
              />
            ) : generate.isError ? (
              <Alert variant="danger" live>
                {toApiError(generate.error).message}
              </Alert>
            ) : null}
            {inputsError ? (
              <Alert variant="danger" live>
                {toApiError(inputsError).message}
              </Alert>
            ) : null}
            {notice ? (
              <Alert variant="warning" live>
                {notice}
              </Alert>
            ) : null}
          </div>
        </div>
      </div>

      {preparation ? (
        <div hidden={step !== 'review'}>
          {draft ? (
            <PreparationReview
              preparation={preparation}
              draft={draft}
              onDraftChange={(content) => setDraftState({ base: serverKey, content })}
              dirty={dirty}
              onSave={saveReview}
              onReset={() => setDraftState(null)}
              saving={saveContent.isPending}
              onStatusChange={changeStatus}
              statusPending={saveStatus.isPending}
              documents={documents.data ?? []}
              consultations={consultations.data ?? []}
            />
          ) : (
            <EmptyState
              icon={ClipboardList}
              title={t('review.emptyTitle')}
              description={t('review.emptyDescription')}
              action={
                <Button variant="secondary" onClick={() => setStep('inputs')}>
                  {t('editor.step1')}
                </Button>
              }
            />
          )}
        </div>
      ) : null}

      <ConfirmDialog
        open={confirm !== null}
        title={confirm?.kind === 'delete' ? t('editor.deleteTitle') : t('generate.overwriteTitle')}
        description={
          confirm?.kind === 'delete'
            ? t('editor.deleteDescription')
            : t('generate.overwriteDescription')
        }
        confirmLabel={
          confirm?.kind === 'delete' ? t('editor.delete') : t('generate.overwriteConfirm')
        }
        loading={remove.isPending}
        onCancel={() => setConfirm(null)}
        onConfirm={() => {
          if (!preparation || !confirm) return;
          if (confirm.kind === 'delete') {
            remove.mutate(preparation.id, {
              onSuccess: () => {
                toast.success(t('editor.deleted'));
                navigate('/patient/preparations', { replace: true });
              },
              onError: (error) => {
                setConfirm(null);
                toast.error(toApiError(error).message);
              },
            });
            return;
          }
          setConfirm(null);
          if (confirm.kind === 'generate') runGenerate(preparation.id, true);
          else applyManual(preparation.id, confirm.content);
        }}
      />
    </>
  );
}
