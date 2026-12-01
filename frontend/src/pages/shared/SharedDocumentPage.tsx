import { Download, ExternalLink, Lock, Quote } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useParams } from 'react-router';

import { AccessEnded, isAccessEndedError } from '@/components/shared/AccessEnded';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardHeader,
  DateText,
  ErrorState,
  LoadingState,
  PageHeader,
  ProvenanceBadge,
  useToast,
} from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import {
  openSharedDocumentFile,
  useSharedDocument,
  useSharedPatients,
} from '@/services/api/shared';
import { isApiError } from '@/services/http';
import type {
  DocumentAISummary,
  DocumentDetailOut,
  FileDisposition,
  GroundedItem,
} from '@/types/api';

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} Ko`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
}

function Grounded({ items }: { items: GroundedItem[] }) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map((item, index) => (
        <li key={index} className="rounded-lg border border-ink-100 bg-white p-3">
          <p className="text-ink-900">{item.text}</p>
          <blockquote className="mt-1.5 flex gap-2 border-s-2 border-info ps-3 text-sm text-ink-700 italic">
            <Quote aria-hidden className="mt-0.5 size-3.5 shrink-0 text-info" />« {item.quote} »
          </blockquote>
        </li>
      ))}
    </ul>
  );
}

function AISummary({ summary }: { summary: DocumentAISummary }) {
  const { t } = useTranslation('shared');
  return (
    <Card as="section" aria-labelledby="ai-summary-title" className="border-ai-100">
      <CardHeader
        titleId="ai-summary-title"
        title={t('document.summaryTitle')}
        actions={<ProvenanceBadge origin="ai" />}
      />
      <Alert variant="warning" className="mb-4">
        {summary.disclaimer || t('document.summaryDisclaimer')}
      </Alert>
      <p className="whitespace-pre-line text-ink-900">{summary.summary}</p>
      {summary.key_points.length ? (
        <section className="mt-4">
          <h3 className="mb-2 font-semibold text-ink-800">{t('document.keyPoints')}</h3>
          <Grounded items={summary.key_points} />
        </section>
      ) : null}
      {summary.dates.length ? (
        <section className="mt-4">
          <h3 className="mb-2 font-semibold text-ink-800">{t('document.dates')}</h3>
          <Grounded items={summary.dates} />
        </section>
      ) : null}
      {summary.limitations.length ? (
        <section className="mt-4">
          <h3 className="mb-2 font-semibold text-ink-800">{t('document.limitations')}</h3>
          <ul className="list-disc ps-5 text-sm text-ink-800">
            {summary.limitations.map((limitation, index) => (
              <li key={index}>{limitation}</li>
            ))}
          </ul>
        </section>
      ) : null}
      <p className="mt-4 text-xs text-ink-600">
        {t('document.grounding', {
          verified: summary.grounding.items_verified,
          total: summary.grounding.items_total,
          rejected: summary.grounding.items_rejected,
        })}{' '}
        · {t('document.model', { model: summary.model })} ·{' '}
        <DateText value={summary.generated_at} format="datetime" />
      </p>
    </Card>
  );
}

function FileActions({
  document,
  canDownload,
}: {
  document: DocumentDetailOut;
  canDownload: boolean | null;
}) {
  const { t } = useTranslation('shared');
  const toast = useToast();
  const [busy, setBusy] = useState<FileDisposition | null>(null);

  if (canDownload === null) return null;
  if (!canDownload) {
    return (
      <Alert variant="info" icon={Lock} title={t('document.noDownloadTitle')}>
        {t('document.noDownload')}
      </Alert>
    );
  }
  const open = (disposition: FileDisposition) => {
    setBusy(disposition);
    openSharedDocumentFile(document, disposition)
      .catch((error: unknown) => {
        const message =
          isApiError(error) && error.code === 'download_not_permitted'
            ? t('document.noDownload')
            : error instanceof Error
              ? error.message
              : t('common:errors.generic');
        toast.error(t('document.fileFailed'), message);
      })
      .finally(() => setBusy(null));
  };
  return (
    <div className="flex flex-wrap gap-2">
      <Button
        variant="secondary"
        leftIcon={ExternalLink}
        loading={busy === 'inline'}
        onClick={() => open('inline')}
      >
        {t('document.openFile')}
      </Button>
      <Button
        leftIcon={Download}
        loading={busy === 'attachment'}
        onClick={() => open('attachment')}
      >
        {t('common:actions.download')}
      </Button>
    </div>
  );
}

/** A document the patient shared: metadata, extracted text, grounded AI summary, file if allowed. */
export default function SharedDocumentPage() {
  const { t } = useTranslation('shared');
  const { homePath } = useAuth();
  const params = useParams();
  const documentId = Number(params.documentId);
  const validId = Number.isInteger(documentId) && documentId > 0;
  const document = useSharedDocument(validId ? documentId : undefined);
  // The list of shared patients is not audited: it tells whether the grant allows downloads.
  const patients = useSharedPatients();

  if (!validId) return <AccessEnded kind="document" />;
  if (document.isPending) return <LoadingState label={t('document.loading')} />;
  if (document.isError) {
    if (isAccessEndedError(document.error)) {
      return (
        <>
          <PageHeader
            title={t('document.endedTitle')}
            back={{ to: homePath, label: t('ended.back') }}
          />
          <AccessEnded kind="document" />
        </>
      );
    }
    return (
      <ErrorState
        error={document.error}
        onRetry={() => void document.refetch()}
        retrying={document.isFetching}
      />
    );
  }

  const doc = document.data;
  const grant = patients.data?.find((p) => p.patient_id === doc.patient_id)?.grant;
  const canDownload = grant ? grant.can_download : patients.isError ? false : null;

  return (
    <>
      <PageHeader
        title={doc.title}
        eyebrow={t(`common:enum.DocumentCategory.${doc.category}`)}
        back={{ to: `/shared/patients/${doc.patient_id}`, label: t('document.back') }}
        actions={<FileActions document={doc} canDownload={canDownload} />}
      />
      <div className="flex flex-col gap-5">
        <Card as="section" aria-labelledby="doc-meta-title">
          <CardHeader titleId="doc-meta-title" title={t('document.metaTitle')} />
          <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt className="font-medium text-ink-600">{t('document.date')}</dt>
              <dd className="text-ink-900">
                <DateText
                  value={doc.document_date}
                  format="date"
                  fallback={t('common:ui.notAvailable')}
                />
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('document.addedOn')}</dt>
              <dd className="text-ink-900">
                <DateText value={doc.created_at} format="datetime" />
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('document.file')}</dt>
              <dd className="break-all text-ink-900">
                {doc.original_filename} · {formatSize(doc.size_bytes)}
              </dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('document.textSource')}</dt>
              <dd className="text-ink-900">{t(`common:enum.TextSource.${doc.text_source}`)}</dd>
            </div>
            <div>
              <dt className="font-medium text-ink-600">{t('document.origin')}</dt>
              <dd>
                <ProvenanceBadge origin="patient" label={t('patient.addedByPatient')} />
              </dd>
            </div>
          </dl>
          {doc.notes ? (
            <p className="mt-4 text-sm text-ink-800">
              <span className="font-medium">{t('document.patientNotes')} :</span> {doc.notes}
            </p>
          ) : null}
        </Card>

        <Card as="section" aria-labelledby="doc-text-title">
          <CardHeader
            titleId="doc-text-title"
            title={t('document.textTitle')}
            actions={<ProvenanceBadge origin="document" />}
          />
          {doc.text_content ? (
            <div
              className="max-h-[28rem] overflow-y-auto rounded-lg border border-ink-100 bg-ink-50 p-4 font-mono text-sm leading-relaxed whitespace-pre-wrap text-ink-900"
              tabIndex={0}
              aria-label={t('document.textTitle')}
            >
              {doc.text_content}
            </div>
          ) : (
            <p className="text-sm text-ink-600">
              {t('document.noText')}{' '}
              <Badge tone="neutral">{t(`common:enum.OcrStatus.${doc.ocr_status}`)}</Badge>
            </p>
          )}
        </Card>

        {doc.ai_summary ? (
          <AISummary summary={doc.ai_summary} />
        ) : (
          <p className="text-sm text-ink-600">{t('document.noSummary')}</p>
        )}
      </div>
    </>
  );
}
