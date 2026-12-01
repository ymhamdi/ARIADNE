import { useRef, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { Button } from './Button';
import { Modal } from './Modal';

export interface ConfirmDialogProps {
  open: boolean;
  title: ReactNode;
  description?: ReactNode;
  /** Extra content, e.g. a password field (Enter in it confirms). */
  children?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  /** `danger` for destructive actions (default). */
  tone?: 'danger' | 'primary';
  /** Pending state of the confirmed action (mutation.isPending): disables both buttons. */
  loading?: boolean;
  confirmDisabled?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

/**
 * Confirmation for destructive actions (role="alertdialog"). Focus starts on "Annuler" so a stray
 * Enter never confirms by accident.
 */
export function ConfirmDialog({
  open,
  title,
  description,
  children,
  confirmLabel,
  cancelLabel,
  tone = 'danger',
  loading = false,
  confirmDisabled = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const { t } = useTranslation();
  const cancelRef = useRef<HTMLButtonElement>(null);
  const close = () => {
    if (!loading) onCancel();
  };
  return (
    <Modal
      open={open}
      onClose={close}
      role="alertdialog"
      size="sm"
      title={title}
      description={description}
      initialFocusRef={cancelRef}
      closeOnBackdrop={!loading}
      hideCloseButton
      onSubmit={(event) => {
        event.preventDefault();
        if (!loading && !confirmDisabled) onConfirm();
      }}
      footer={
        <>
          <Button ref={cancelRef} variant="secondary" onClick={close} disabled={loading}>
            {cancelLabel ?? t('actions.cancel')}
          </Button>
          <Button
            type="submit"
            variant={tone === 'danger' ? 'danger' : 'primary'}
            loading={loading}
            disabled={confirmDisabled}
          >
            {confirmLabel ?? t('actions.confirm')}
          </Button>
        </>
      }
    >
      {children}
    </Modal>
  );
}
