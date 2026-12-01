import { RefreshCw } from 'lucide-react';
import { useState, useSyncExternalStore } from 'react';
import { useTranslation } from 'react-i18next';

import { Button } from '@/components/ui';

import {
  applyPwaUpdate,
  dismissPwaUpdate,
  getPwaNeedRefresh,
  subscribePwaNeedRefresh,
} from './pwaUpdate';

/** "A new version is available" banner (only when the service worker found an update). */
export function PwaUpdateNotice() {
  const { t } = useTranslation();
  const needRefresh = useSyncExternalStore(subscribePwaNeedRefresh, getPwaNeedRefresh, () => false);
  const [updating, setUpdating] = useState(false);
  if (!needRefresh) return null;
  return (
    <div
      role="status"
      className="fixed inset-x-4 top-4 z-[70] mx-auto flex max-w-xl flex-wrap items-center gap-3 rounded-xl border border-brand-200 bg-white p-4 shadow-overlay"
    >
      <RefreshCw aria-hidden className="size-5 shrink-0 text-brand-600" />
      <p className="min-w-0 flex-1 text-sm font-medium text-ink-900">{t('pwa.updateAvailable')}</p>
      <div className="flex gap-2">
        <Button variant="ghost" size="sm" onClick={dismissPwaUpdate}>
          {t('pwa.later')}
        </Button>
        <Button
          size="sm"
          loading={updating}
          onClick={() => {
            setUpdating(true);
            void applyPwaUpdate();
          }}
        >
          {t('pwa.updateNow')}
        </Button>
      </div>
    </div>
  );
}
