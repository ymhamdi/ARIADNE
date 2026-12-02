import {
  CircleCheck,
  CircleExclamationPoint,
  Info,
  TriangleExclamationPoint,
  X,
  type LucideIcon,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { useTranslation } from 'react-i18next';

import { cn } from './cn';
import { ToastContext, type ToastApi, type ToastOptions, type ToastTone } from './toastContext';

interface ToastRecord extends ToastOptions {
  id: string;
  tone: ToastTone;
}

const MAX_VISIBLE = 4;

const toneStyles: Record<ToastTone, { icon: LucideIcon; className: string }> = {
  info: { icon: Info, className: 'text-info' },
  success: { icon: CircleCheck, className: 'text-success' },
  warning: { icon: TriangleExclamationPoint, className: 'text-warning' },
  danger: { icon: CircleExclamationPoint, className: 'text-danger' },
};

function ToastItem({ toast, onDismiss }: { toast: ToastRecord; onDismiss: (id: string) => void }) {
  const { t } = useTranslation();
  const [paused, setPaused] = useState(false);
  const duration = toast.duration ?? (toast.tone === 'danger' ? 8000 : 5000);

  useEffect(() => {
    if (paused || duration <= 0) return undefined;
    const timer = window.setTimeout(() => onDismiss(toast.id), duration);
    return () => window.clearTimeout(timer);
  }, [paused, duration, toast.id, onDismiss]);

  const { icon: Icon, className } = toneStyles[toast.tone];
  return (
    <div
      role={toast.tone === 'danger' ? 'alert' : 'status'}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      className="pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl border border-ink-200 bg-white p-4 shadow-raised motion-safe:animate-pop-in"
    >
      <Icon aria-hidden className={cn('mt-0.5 size-5 shrink-0', className)} />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold text-ink-900">{toast.title}</p>
        {toast.description ? (
          <p className="mt-0.5 text-sm text-ink-600">{toast.description}</p>
        ) : null}
        {toast.action ? (
          <button
            type="button"
            onClick={() => {
              toast.action?.onClick();
              onDismiss(toast.id);
            }}
            className="mt-2 inline-flex min-h-9 items-center text-sm font-semibold text-brand-700 underline-offset-2 hover:underline"
          >
            {toast.action.label}
          </button>
        ) : null}
      </div>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        aria-label={t('actions.dismiss')}
        title={t('actions.dismiss')}
        className="-me-1 -mt-1 inline-flex size-9 shrink-0 items-center justify-center rounded-lg text-ink-500 hover:bg-ink-100 hover:text-ink-900"
      >
        <X aria-hidden className="size-4" />
      </button>
    </div>
  );
}

/** Provides `useToast()` and renders the notification stack (polite live region). */
export function ToastProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const [toasts, setToasts] = useState<ToastRecord[]>([]);
  const counter = useRef(0);

  const dismiss = useCallback((id: string) => {
    setToasts((list) => list.filter((toast) => toast.id !== id));
  }, []);

  const show = useCallback((options: ToastOptions) => {
    counter.current += 1;
    const id = `toast-${counter.current}`;
    setToasts((list) => [
      ...list.slice(-(MAX_VISIBLE - 1)),
      { ...options, id, tone: options.tone ?? 'info' },
    ]);
    return id;
  }, []);

  const api = useMemo<ToastApi>(
    () => ({
      show,
      dismiss,
      success: (title, description) => show({ title, description, tone: 'success' }),
      info: (title, description) => show({ title, description, tone: 'info' }),
      warning: (title, description) => show({ title, description, tone: 'warning' }),
      error: (title, description) => show({ title, description, tone: 'danger' }),
    }),
    [show, dismiss],
  );

  return (
    <ToastContext.Provider value={api}>
      {children}
      {createPortal(
        // Below lg: top-anchored under the 4 rem header. At the bottom, toasts covered the sticky save
        // bars and the actions of bottom-sheet dialogs on phones (E2E QA 2026-12-02).
        <section
          aria-label={t('ui.toastRegion')}
          className="pointer-events-none fixed inset-x-0 top-0 z-[60] flex flex-col items-center gap-2 p-4 pt-[calc(4.5rem+env(safe-area-inset-top))] lg:top-auto lg:bottom-0 lg:items-end lg:pt-4 lg:pb-6"
        >
          {toasts.map((toast) => (
            <ToastItem key={toast.id} toast={toast} onDismiss={dismiss} />
          ))}
        </section>,
        document.body,
      )}
    </ToastContext.Provider>
  );
}
