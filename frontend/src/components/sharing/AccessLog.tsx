import { ScrollText } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { EmptyState, ErrorState, LoadingState, Pagination } from '@/components/ui';
import { useCurrentUser } from '@/contexts/AuthContext';
import { useMyAudit } from '@/services/api/audit';
import { useDocuments } from '@/services/api/documents';
import type { AuditLogOut } from '@/types/api';

import { AuditEventList } from './AuditEventList';

const PAGE_SIZE = 20;

/** "Journal d'accès": who viewed what and when, including refused attempts (GET /audit/mine). */
export function AccessLog() {
  const { t } = useTranslation('sharing');
  const me = useCurrentUser();
  const [offset, setOffset] = useState(0);
  const log = useMyAudit({ limit: PAGE_SIZE, offset });
  const documents = useDocuments();

  const resourceName = useMemo(() => {
    const titles = new Map((documents.data ?? []).map((d) => [d.id, d.title]));
    return (entry: AuditLogOut) =>
      entry.resource_type === 'document' && entry.resource_id !== null
        ? (titles.get(entry.resource_id) ?? null)
        : null;
  }, [documents.data]);

  return (
    <div className="flex flex-col gap-4">
      <p className="max-w-2xl text-sm text-ink-600">{t('log.intro')}</p>
      {log.isPending ? (
        <LoadingState />
      ) : log.isError ? (
        <ErrorState
          error={log.error}
          onRetry={() => void log.refetch()}
          retrying={log.isFetching}
        />
      ) : log.data.items.length === 0 ? (
        <EmptyState icon={ScrollText} title={t('log.empty')} description={t('log.emptyHint')} />
      ) : (
        <>
          <AuditEventList
            events={log.data.items}
            meId={me.id}
            resourceName={resourceName}
            label={t('log.title')}
          />
          <Pagination
            total={log.data.total}
            limit={log.data.limit}
            offset={log.data.offset}
            onOffsetChange={setOffset}
          />
        </>
      )}
    </div>
  );
}
