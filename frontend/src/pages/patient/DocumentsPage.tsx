import { FileText, Sparkles, Upload } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { formatFileSize } from '@/components/documents/documentFile';
import { DocumentUploadDialog } from '@/components/documents/DocumentUploadDialog';
import { useDebouncedValue } from '@/components/directory/useDebouncedValue';
import {
  Badge,
  Button,
  Card,
  DateText,
  EmptyState,
  ErrorState,
  FormField,
  Input,
  LoadingState,
  PageHeader,
  Select,
  Table,
} from '@/components/ui';
import { useDocuments } from '@/services/api/documents';
import { DOCUMENT_CATEGORIES, type DocumentCategory } from '@/types/api';

function isCategory(value: string): value is DocumentCategory {
  return (DOCUMENT_CATEGORIES as readonly string[]).includes(value);
}

/** The patient's documents: upload (also opened by `?upload=1`), category filter and search. */
export default function DocumentsPage() {
  const { t, i18n } = useTranslation('documents');
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [category, setCategory] = useState('');
  const [search, setSearch] = useState('');
  const q = useDebouncedValue(search.trim());
  const documents = useDocuments({
    category: isCategory(category) ? category : undefined,
    q: q || undefined,
  });
  const uploadOpen = searchParams.get('upload') === '1';
  const filtered = category !== '' || q !== '';

  const setUploadOpen = (open: boolean) =>
    setSearchParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        if (open) next.set('upload', '1');
        else next.delete('upload');
        return next;
      },
      { replace: true },
    );

  const addButton = (
    <Button leftIcon={Upload} onClick={() => setUploadOpen(true)}>
      {t('add')}
    </Button>
  );

  return (
    <>
      <PageHeader title={t('title')} description={t('description')} actions={addButton} />

      <Card padding="sm" className="mb-5">
        <form
          role="search"
          aria-label={t('filters.label')}
          onSubmit={(event) => event.preventDefault()}
          className="grid grid-cols-1 gap-4 sm:grid-cols-[minmax(0,1fr)_16rem]"
        >
          <FormField label={t('filters.search')}>
            <Input
              type="search"
              value={search}
              maxLength={200}
              placeholder={t('filters.searchPlaceholder')}
              onChange={(event) => setSearch(event.target.value)}
            />
          </FormField>
          <FormField label={t('filters.category')}>
            <Select
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              placeholder={t('filters.allCategories')}
              options={DOCUMENT_CATEGORIES.map((code) => ({
                value: code,
                label: t(`common:enum.DocumentCategory.${code}`),
              }))}
            />
          </FormField>
        </form>
      </Card>

      {documents.isPending ? (
        <LoadingState />
      ) : documents.isError ? (
        <ErrorState
          error={documents.error}
          onRetry={() => void documents.refetch()}
          retrying={documents.isFetching}
        />
      ) : documents.data.length === 0 ? (
        filtered ? (
          <EmptyState
            icon={FileText}
            title={t('list.filteredEmptyTitle')}
            description={t('list.filteredEmptyDescription')}
            action={
              <Button
                variant="secondary"
                onClick={() => {
                  setCategory('');
                  setSearch('');
                }}
              >
                {t('filters.reset')}
              </Button>
            }
          />
        ) : (
          <EmptyState
            icon={FileText}
            title={t('list.emptyTitle')}
            description={t('list.emptyDescription')}
            action={addButton}
          />
        )
      ) : (
        <Table
          caption={t('list.caption')}
          rows={documents.data}
          getRowKey={(document) => document.id}
          columns={[
            {
              key: 'title',
              header: t('list.title'),
              primary: true,
              cell: (document) => (
                <Link
                  to={`/patient/documents/${document.id}`}
                  className="font-medium text-brand-700 underline-offset-2 hover:underline"
                >
                  {document.title}
                </Link>
              ),
            },
            {
              key: 'category',
              header: t('list.category'),
              cell: (document) => t(`common:enum.DocumentCategory.${document.category}`),
            },
            {
              key: 'date',
              header: t('list.date'),
              cell: (document) => (
                <DateText value={document.document_date} fallback={t('list.noDate')} />
              ),
            },
            {
              key: 'text',
              header: t('list.text'),
              cell: (document) =>
                document.has_text ? (
                  <Badge tone="success">{t('list.hasText')}</Badge>
                ) : (
                  <Badge tone="neutral">{t('list.noText')}</Badge>
                ),
            },
            {
              key: 'summary',
              header: t('list.summary'),
              cell: (document) =>
                document.has_ai_summary ? (
                  <Badge tone="ai" icon={Sparkles}>
                    {t('list.hasSummary')}
                  </Badge>
                ) : (
                  <span className="text-ink-600">{t('list.noSummary')}</span>
                ),
            },
            {
              key: 'added',
              header: t('list.added'),
              hideOnMobile: true,
              cell: (document) => (
                <span className="text-ink-700">
                  <DateText value={document.created_at} /> ·{' '}
                  {formatFileSize(document.size_bytes, i18n.language)}
                </span>
              ),
            },
          ]}
        />
      )}

      <DocumentUploadDialog
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        onUploaded={(document) => navigate(`/patient/documents/${document.id}`)}
      />
    </>
  );
}
