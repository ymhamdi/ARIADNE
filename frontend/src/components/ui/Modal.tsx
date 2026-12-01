import { X } from 'lucide-react';
import { useId, useRef, type FormEvent, type ReactNode, type RefObject } from 'react';
import { createPortal } from 'react-dom';
import { useTranslation } from 'react-i18next';

import { cn } from './cn';
import { IconButton } from './IconButton';
import { useDialog } from './useDialog';

const sizes = {
  sm: 'sm:max-w-md',
  md: 'sm:max-w-lg',
  lg: 'sm:max-w-2xl',
  xl: 'sm:max-w-4xl',
} as const;

export interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  description?: ReactNode;
  children?: ReactNode;
  /** Action buttons (stacked on phones, aligned to the end on larger screens). */
  footer?: ReactNode;
  size?: keyof typeof sizes;
  initialFocusRef?: RefObject<HTMLElement | null>;
  closeOnBackdrop?: boolean;
  closeOnEscape?: boolean;
  hideCloseButton?: boolean;
  role?: 'dialog' | 'alertdialog';
  /** Wraps body + footer in a <form noValidate> (Enter submits; put type="submit" in footer). */
  onSubmit?: (event: FormEvent<HTMLFormElement>) => void;
  className?: string;
}

/**
 * Accessible modal dialog: rendered in a portal, aria-modal, labelled by its title, focus trapped,
 * Escape closes, focus returns to the opener. Bottom sheet on phones, centred on larger screens.
 */
export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  size = 'md',
  initialFocusRef,
  closeOnBackdrop = true,
  closeOnEscape = true,
  hideCloseButton = false,
  role = 'dialog',
  onSubmit,
  className,
}: ModalProps) {
  const { t } = useTranslation();
  const panelRef = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  useDialog({ open, onClose, containerRef: panelRef, initialFocusRef, closeOnEscape });

  if (!open) return null;

  const content = (
    <>
      <div className="flex items-start justify-between gap-4 border-b border-ink-100 px-5 py-4 sm:px-6">
        <div className="min-w-0">
          <h2 id={titleId} className="text-lg font-semibold text-ink-900">
            {title}
          </h2>
          {description ? (
            <div id={descriptionId} className="mt-1 text-sm text-ink-600">
              {description}
            </div>
          ) : null}
        </div>
        {hideCloseButton ? null : (
          <IconButton
            icon={X}
            label={t('actions.close')}
            onClick={onClose}
            className="-me-2 -mt-1"
          />
        )}
      </div>
      {children !== undefined && children !== null && children !== false ? (
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4 sm:px-6">{children}</div>
      ) : null}
      {footer ? (
        <div className="flex flex-col-reverse gap-2 border-t border-ink-100 bg-ink-50 px-5 py-4 sm:flex-row sm:justify-end sm:px-6">
          {footer}
        </div>
      ) : null}
    </>
  );

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-6">
      <div
        aria-hidden
        className="absolute inset-0 bg-ink-900/50 motion-safe:animate-fade-in"
        onClick={closeOnBackdrop ? onClose : undefined}
      />
      <div
        ref={panelRef}
        role={role}
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        tabIndex={-1}
        className={cn(
          'relative flex max-h-[92dvh] w-full flex-col overflow-hidden rounded-t-2xl bg-white shadow-overlay outline-none',
          'motion-safe:animate-pop-in sm:rounded-2xl',
          sizes[size],
          className,
        )}
      >
        {onSubmit ? (
          <form noValidate onSubmit={onSubmit} className="flex min-h-0 flex-1 flex-col">
            {content}
          </form>
        ) : (
          content
        )}
      </div>
    </div>,
    document.body,
  );
}
