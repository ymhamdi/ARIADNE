import { useEffect, useRef, type RefObject } from 'react';

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'area[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  'iframe',
  '[contenteditable="true"]',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

/** Focusable descendants in DOM order (hidden / inert ones excluded). */
export function getFocusableElements(container: HTMLElement): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
    (element) => !element.closest('[inert], [aria-hidden="true"]') && element.tabIndex >= 0,
  );
}

/** Open dialogs, top-most last: only the top-most one reacts to Escape / Tab. */
const dialogStack: symbol[] = [];
let scrollLockCount = 0;
let savedBodyOverflow = '';

export interface UseDialogOptions {
  open: boolean;
  onClose: () => void;
  /** The element with role="dialog". */
  containerRef: RefObject<HTMLElement | null>;
  /** Element focused on open (default: first focusable element, else the dialog itself). */
  initialFocusRef?: RefObject<HTMLElement | null>;
  closeOnEscape?: boolean;
}

/**
 * Modal behaviour shared by Modal and Drawer: focus moved inside on open, Tab / Shift+Tab trapped,
 * Escape closes, body scroll locked, focus returned to the opener on close. Supports stacking.
 */
export function useDialog({
  open,
  onClose,
  containerRef,
  initialFocusRef,
  closeOnEscape = true,
}: UseDialogOptions): void {
  const onCloseRef = useRef(onClose);
  useEffect(() => {
    onCloseRef.current = onClose;
  });

  useEffect(() => {
    if (!open) return undefined;
    const id = Symbol('dialog');
    dialogStack.push(id);
    const isTopMost = () => dialogStack[dialogStack.length - 1] === id;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;

    if (scrollLockCount === 0) {
      savedBodyOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
    }
    scrollLockCount += 1;

    const container = containerRef.current;
    const initial =
      initialFocusRef?.current ?? (container ? getFocusableElements(container)[0] : undefined);
    (initial ?? container)?.focus({ preventScroll: true });

    const onKeyDown = (event: KeyboardEvent) => {
      if (!isTopMost()) return;
      const node = containerRef.current;
      if (!node) return;
      if (event.key === 'Escape' && closeOnEscape) {
        event.preventDefault();
        event.stopPropagation();
        onCloseRef.current();
        return;
      }
      if (event.key !== 'Tab') return;
      const items = getFocusableElements(node);
      const first = items[0];
      const last = items[items.length - 1];
      if (!first || !last) {
        event.preventDefault();
        node.focus();
        return;
      }
      const active = document.activeElement;
      const outside = !(active instanceof Node) || !node.contains(active);
      if (event.shiftKey && (active === first || outside)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (active === last || outside)) {
        event.preventDefault();
        first.focus();
      }
    };

    const onFocusIn = (event: FocusEvent) => {
      if (!isTopMost()) return;
      const node = containerRef.current;
      if (node && event.target instanceof Node && !node.contains(event.target)) {
        (getFocusableElements(node)[0] ?? node).focus({ preventScroll: true });
      }
    };

    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('focusin', onFocusIn);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('focusin', onFocusIn);
      const index = dialogStack.indexOf(id);
      if (index >= 0) dialogStack.splice(index, 1);
      scrollLockCount -= 1;
      if (scrollLockCount === 0) document.body.style.overflow = savedBodyOverflow;
      if (opener?.isConnected) opener.focus({ preventScroll: true });
    };
  }, [open, containerRef, initialFocusRef, closeOnEscape]);
}
