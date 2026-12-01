import { X } from 'lucide-react';
import { useId, useRef, type ReactNode, type RefObject } from 'react';
import { createPortal } from 'react-dom';
import { useTranslation } from 'react-i18next';

import { cn } from './cn';
import { IconButton } from './IconButton';
import { useDialog } from './useDialog';

const sides = {
  start:
    'inset-y-0 start-0 h-full w-[min(22rem,88vw)] motion-safe:animate-slide-in-start rtl:motion-safe:animate-slide-in-end',
  end: 'inset-y-0 end-0 h-full w-[min(26rem,92vw)] motion-safe:animate-slide-in-end rtl:motion-safe:animate-slide-in-start',
  bottom:
    'inset-x-0 bottom-0 max-h-[85dvh] rounded-t-2xl pb-[env(safe-area-inset-bottom)] motion-safe:animate-slide-up',
} as const;

export interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children?: ReactNode;
  footer?: ReactNode;
  /** `bottom` = sheet (mobile menus), `start` / `end` = side panels. */
  side?: keyof typeof sides;
  initialFocusRef?: RefObject<HTMLElement | null>;
  className?: string;
}

/** Side panel / bottom sheet with the same accessibility guarantees as Modal. */
export function Drawer({
  open,
  onClose,
  title,
  children,
  footer,
  side = 'end',
  initialFocusRef,
  className,
}: DrawerProps) {
  const { t } = useTranslation();
  const panelRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  useDialog({ open, onClose, containerRef: panelRef, initialFocusRef });

  if (!open) return null;

  return createPortal(
    <div className="fixed inset-0 z-50">
      <div
        aria-hidden
        className="absolute inset-0 bg-ink-900/50 motion-safe:animate-fade-in"
        onClick={onClose}
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={cn(
          'absolute flex flex-col bg-white shadow-overlay outline-none',
          sides[side],
          className,
        )}
      >
        <div className="flex items-center justify-between gap-4 border-b border-ink-100 px-5 py-3">
          <h2 id={titleId} className="text-base font-semibold text-ink-900">
            {title}
          </h2>
          <IconButton icon={X} label={t('actions.close')} onClick={onClose} className="-me-2" />
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
        {footer ? <div className="border-t border-ink-100 px-5 py-4">{footer}</div> : null}
      </div>
    </div>,
    document.body,
  );
}
