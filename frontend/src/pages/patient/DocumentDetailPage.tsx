import { Download, ExternalLink, Pencil, Trash } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router';

import { formatFileSize } from '@/components/documents/documentFile';
import { DocumentMetadataDialog } from '@/components/documents/DocumentMetadataDialog';
import { DocumentSummaryCard } from '@/components/documents/DocumentSummaryCard';
import { DocumentTextCard } from '@/components/documents/DocumentTextCard';
import {
  Badge,
  Button,
  ButtonLink,
  Card,
  CardHeader,
  ConfirmDialog,
  DateText,
  ErrorState,
  LoadingState,
  PageHeader,
  ProvenanceBadge,
  useToast,
} from '@/components/ui';
import { openDocumentFile, useDeleteDocument, useDocument } from '@/services/api/documents';
import { toApiError } from '@/services/http';
import type { DocumentDetailOut, FileDisposition } from '@/types/api';

export default function DocumentDetailPage() {
  const { t } = useTranslation('documents');
  const { documentId } = useParams();
  const id = Number(documentId);
  const valid = Number.isInteger(id) && id > 0;
  const document = useDocument(valid ? id : undefined);

  if (!valid || document.isError) {
    const notFound = !valid || toApiError(document.error).status === 404;
    return (
      <>
        <PageHeader
          title={t('detail.notFoundTitle')}
          back={{ to: '/patient/documents', label: t('detail.back') }}
        />
        <ErrorState
          error={notFound ? undefined : document.error}
          title={notFound ? t('detail.notFoundTitle') : undefined}
          description={notFound ? t('detail.notFoundDescription') : undefined}
          onRetry={notFound ? undefined : () => void document.refetch()}
          retrying={document.isFetching}
        />
      </>
    );
  }
  if (document.isPending) return <LoadingState />;
  return <DocumentDetail document={document.data} />;
}

function DocumentDetail({ document }: { document: DocumentDetailOut }) {
  const { t, i18n } = useTranslation('documents');
  const toast = useToast();
  const navigate = useNavigate();
  const remove = useDeleteDocument();
  const [editingText, setEditingText] = useState(false);
  const [metadataOpen, setMetadataOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [opening, setOpening] = useState<FileDisposition | null>(null);

  const open = (disposition: FileDisposition) => {
    setOpening(disposition);
    openDocumentFile(document, disposition)
      .catch((error: unknown) => toast.error(t('detail.openError'), toApiError(error).message))
      .finally(() => setOpening(null));
  };
  const enterText = () => {
    setEditingText(true);
    window.document
      .getElementById('document-text-title')
      ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <>
      <PageHeader
        title={document.title}
        back={{ to: '/patient/documents', label: t('detail.back') }}
        eyebrow={
          <Badge tone="info">{t(`common:enum.DocumentCategory.${document.category}`)}</Badge>
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              leftIcon={ExternalLink}
              loading={opening === 'inline'}
              onClick={() => open('inline')}
            >
              {t('detail.open')}
            </Button>
            <Button
              variant="secondary"
              leftIcon={Download}
              loading={opening === 'attachment'}
              onClick={() => open('attachment')}
            >
              {t('detail.download')}
            </Button>
          </div>
        }
      />

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-6 lg:col-span-2">
          <DocumentSummaryCard document={document} onEnterText={enterText} />
          <DocumentTextCard
            document={document}
            editing={editingText}
            onEditingChange={setEditingText}
          />
        </div>

        <Card as="aside" aria-labelledby="document-info-title" className="lg:sticky lg:top-6">
          <CardHeader titleId="document-info-title" title={t('detail.info')} titleAs="h2" />
          <dl className="mt-3 flex flex-col divide-y divide-ink-100 text-sm">
            <InfoRow label={t('detail.documentDate')}>
              <DateText value={document.document_date} fallback={t('list.noDate')} />
            </InfoRow>
            <InfoRow label={t('detail.addedOn')}>
              <DateText value={document.created_at} format="datetime" />
            </InfoRow>
            <InfoRow label={t('detail.originalFilename')}>
              <span className="break-all">{document.original_filename}</span>
            </InfoRow>
            <InfoRow label={t('detail.type')}>{document.mime_type}</InfoRow>
            <InfoRow label={t('detail.size')}>
              {formatFileSize(document.size_bytes, i18n.language)}
            </InfoRow>
            <InfoRow label={t('detail.notes')}>
              {document.notes ? (
                <span className="whitespace-pre-wrap">{document.notes}</span>
              ) : (
                <span className="text-ink-600 italic">{t('detail.noNotes')}</span>
              )}
            </InfoRow>
            <InfoRow label={t('detail.origin')}>
              <ProvenanceBadge origin="patient" label={t('detail.addedBy')} />
            </InfoRow>
          </dl>
          <div className="mt-4 flex flex-col gap-2">
            <Button variant="secondary" leftIcon={Pencil} onClick={() => setMetadataOpen(true)}>
              {t('detail.edit')}
            </Button>
            <Button variant="danger" leftIcon={Trash} onClick={() => setConfirmDelete(true)}>
              {t('detail.delete')}
            </Button>
            <ButtonLink to="/patient/documents" variant="ghost">
              {t('detail.back')}
            </ButtonLink>
          </div>
        </Card>
      </div>

      <DocumentMetadataDialog
        document={document}
        open={metadataOpen}
        onClose={() => setMetadataOpen(false)}
      />
      <ConfirmDialog
        open={confirmDelete}
        title={t('detail.deleteTitle')}
        description={t('detail.deleteDescription')}
        confirmLabel={t('detail.delete')}
        loading={remove.isPending}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() =>
          remove.mutate(document.id, {
            onSuccess: () => {
              toast.success(t('detail.deleted'));
              navigate('/patient/documents', { replace: true });
            },
            onError: (error) => {
              setConfirmDelete(false);
              toast.error(toApiError(error).message);
            },
          })
        }
      />
    </>
  );
}

function InfoRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 py-2.5 first:pt-0 last:pb-0">
      <dt className="text-ink-600">{label}</dt>
      <dd className="text-ink-900">{children}</dd>
    </div>
  );
}
