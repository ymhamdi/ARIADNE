import { ArrowRight, ClipboardPlus, FileText, NotebookPen } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useParams, useSearchParams } from 'react-router';

import { AccessEnded, isAccessEndedError } from '@/components/shared/AccessEnded';
import { AddCarePlanModal } from '@/components/shared/AddCarePlanModal';
import { PreparationContentView } from '@/components/shared/PreparationContentView';
import { SharedFollowUp } from '@/components/shared/SharedFollowUp';
import {
  Badge,
  Button,
  Card,
  DateText,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  ProvenanceBadge,
  Table,
  Tabs,
} from '@/components/ui';
import { useAuth, useCurrentUser } from '@/contexts/AuthContext';
import {
  useSharedPatient,
  useSharedPatientDocuments,
  useSharedPatientPreparations,
} from '@/services/api/shared';
import type { GrantOut } from '@/types/api';

function DocumentsTab({ patientId }: { patientId: number }) {
  const { t } = useTranslation('shared');
  const documents = useSharedPatientDocuments(patientId);
  if (documents.isPending) return <LoadingState />;
  if (documents.isError) {
    if (isAccessEndedError(documents.error)) return <AccessEnded kind="patient" />;
    return (
      <ErrorState
        error={documents.error}
        onRetry={() => void documents.refetch()}
        retrying={documents.isFetching}
      />
    );
  }
  return (
    <Table
      caption={t('patient.documentsCaption')}
      rows={documents.data}
      getRowKey={(d) => d.id}
      empty={<EmptyState icon={FileText} title={t('patient.noDocuments')} />}
      columns={[
        {
          key: 'title',
          header: t('patient.col.title'),
          primary: true,
          cell: (d) => (
            <Link
              to={`/shared/documents/${d.id}`}
              className="inline-flex min-h-11 items-center gap-1 font-semibold text-brand-700 underline-offset-2 hover:underline"
            >
              {d.title}
              <ArrowRight aria-hidden className="size-4" />
            </Link>
          ),
        },
        {
          key: 'category',
          header: t('patient.col.category'),
          cell: (d) => t(`common:enum.DocumentCategory.${d.category}`),
        },
        {
          key: 'date',
          header: t('patient.col.date'),
          cell: (d) => (
            <DateText
              value={d.document_date}
              format="date"
              fallback={t('common:ui.notAvailable')}
            />
          ),
        },
        {
          key: 'content',
          header: t('patient.col.content'),
          cell: (d) => (
            <span className="flex flex-wrap gap-1.5">
              <ProvenanceBadge origin="patient" compact label={t('patient.addedByPatient')} />
              {d.has_text ? (
                <ProvenanceBadge origin="document" compact label={t('patient.hasText')} />
              ) : null}
              {d.has_ai_summary ? (
                <ProvenanceBadge origin="ai" compact label={t('patient.hasSummary')} />
              ) : null}
            </span>
          ),
        },
      ]}
    />
  );
}

function PreparationsTab({ patientId }: { patientId: number }) {
  const { t } = useTranslation('shared');
  const preparations = useSharedPatientPreparations(patientId);
  if (preparations.isPending) return <LoadingState />;
  if (preparations.isError) {
    if (isAccessEndedError(preparations.error)) return <AccessEnded kind="patient" />;
    return (
      <ErrorState
        error={preparations.error}
        onRetry={() => void preparations.refetch()}
        retrying={preparations.isFetching}
      />
    );
  }
  if (preparations.data.length === 0) {
    return (
      <EmptyState
        icon={NotebookPen}
        title={t('patient.noPreparations')}
        description={t('patient.noPreparationsHint')}
      />
    );
  }
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-ink-600">{t('patient.preparationsIntro')}</p>
      {preparations.data.map((preparation) => (
        <PreparationContentView key={preparation.id} preparation={preparation} />
      ))}
    </div>
  );
}

function GrantSummary({ grant, isDoctor }: { grant: GrantOut; isDoctor: boolean }) {
  const { t } = useTranslation('shared');
  return (
    <Card tone="brand" padding="sm" as="section" aria-label={t('patient.grantLabel')}>
      <div className="flex flex-wrap items-center gap-2 text-sm text-ink-800">
        <span className="font-semibold">{t('patient.grantLabel')} :</span>
        <Badge tone="success">{t('common:enum.GrantStatus.active')}</Badge>
        <span>
          {grant.expires_at ? (
            <>
              {t('patient.until')} <DateText value={grant.expires_at} format="datetime" />
            </>
          ) : (
            t('patient.noExpiry')
          )}
        </span>
        <Badge tone={grant.can_download ? 'brand' : 'neutral'}>
          {t(grant.can_download ? 'patient.downloadAllowed' : 'patient.downloadNotAllowed')}
        </Badge>
        {isDoctor ? (
          <Badge tone={grant.can_add_careplan ? 'success' : 'neutral'}>
            {t(grant.can_add_careplan ? 'patient.careplanAllowed' : 'patient.careplanNotAllowed')}
          </Badge>
        ) : null}
      </div>
      {grant.purpose ? (
        <p className="mt-2 text-sm text-ink-800">
          <span className="font-medium">{t('dashboard.purpose')} :</span> {grant.purpose}
        </p>
      ) : null}
    </Card>
  );
}

/** One patient's shared record, limited to what the ACTIVE grant covers (checked server-side). */
export default function SharedPatientPage() {
  const { t } = useTranslation('shared');
  const { homePath } = useAuth();
  const user = useCurrentUser();
  const params = useParams();
  const patientId = Number(params.patientId);
  const validId = Number.isInteger(patientId) && patientId > 0;
  const patient = useSharedPatient(validId ? patientId : undefined);
  const [searchParams, setSearchParams] = useSearchParams();
  const [adding, setAdding] = useState(false);
  const isDoctor = user.role === 'doctor';

  if (!validId) return <AccessEnded kind="patient" />;
  if (patient.isPending) return <LoadingState label={t('patient.loading')} />;
  if (patient.isError) {
    if (isAccessEndedError(patient.error)) {
      return (
        <>
          <PageHeader
            title={t('patient.endedTitle')}
            back={{ to: homePath, label: t('ended.back') }}
          />
          <AccessEnded kind="patient" />
        </>
      );
    }
    return (
      <ErrorState
        error={patient.error}
        onRetry={() => void patient.refetch()}
        retrying={patient.isFetching}
      />
    );
  }

  const { grant } = patient.data;
  const canAddCarePlan = isDoctor && grant.can_add_careplan;
  const requested = searchParams.get('tab');
  const tab = requested === 'preparations' || requested === 'followup' ? requested : 'documents';
  const location = [patient.data.city, patient.data.governorate].filter(Boolean).join(', ');

  return (
    <>
      <PageHeader
        title={patient.data.full_name}
        eyebrow={t('patient.eyebrow')}
        back={{ to: homePath, label: t('patient.backToList') }}
        description={[
          patient.data.birth_year
            ? t('dashboard.birthYear', { year: patient.data.birth_year })
            : t('dashboard.birthYearUnknown'),
          location || null,
        ]
          .filter(Boolean)
          .join(' · ')}
        actions={
          canAddCarePlan ? (
            <Button leftIcon={ClipboardPlus} onClick={() => setAdding(true)}>
              {t('careplan.open')}
            </Button>
          ) : null
        }
      />
      <div className="flex flex-col gap-5">
        <GrantSummary grant={grant} isDoctor={isDoctor} />
        <Tabs
          label={t('patient.tabsLabel')}
          value={tab}
          onValueChange={(id) => setSearchParams({ tab: id }, { replace: true })}
          items={[
            {
              id: 'documents',
              label: t('patient.tabs.documents'),
              badge: <Badge tone="neutral">{grant.documents.length}</Badge>,
              content: <DocumentsTab patientId={patientId} />,
            },
            {
              id: 'preparations',
              label: t('patient.tabs.preparations'),
              badge: <Badge tone="neutral">{grant.preparations.length}</Badge>,
              content: <PreparationsTab patientId={patientId} />,
            },
            {
              id: 'followup',
              label: t('patient.tabs.followup'),
              content: <SharedFollowUp patientId={patientId} shared={grant.share_followup} />,
            },
          ]}
        />
      </div>
      {adding ? (
        <AddCarePlanModal
          patientId={patientId}
          patientName={patient.data.full_name}
          onClose={() => setAdding(false)}
        />
      ) : null}
    </>
  );
}
