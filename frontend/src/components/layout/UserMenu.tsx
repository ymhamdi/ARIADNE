import { ChevronDown, LogOut, UserRound } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation } from 'react-router';

import { Badge, cn } from '@/components/ui';
import { useAuth, useCurrentUser } from '@/contexts/AuthContext';

import { LanguageSwitcher } from './LanguageSwitcher';

function initialsOf(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join('');
}

const itemClass =
  'flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors';

/** Account disclosure menu of the top bar: identity, profile, language, sign-out. */
export function UserMenu() {
  const { t } = useTranslation();
  const user = useCurrentUser();
  const { logout } = useAuth();
  const [open, setOpen] = useState(false);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const panelId = useId();
  const { pathname } = useLocation();

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return undefined;
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!panelRef.current?.contains(target) && !buttonRef.current?.contains(target)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  return (
    <div className="relative">
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
        className="flex h-11 items-center gap-2 rounded-lg px-1.5 transition-colors hover:bg-ink-100"
      >
        <span
          aria-hidden
          className="flex size-8 items-center justify-center rounded-full bg-brand-900 text-xs font-semibold text-white"
        >
          {initialsOf(user.full_name)}
        </span>
        <span className="hidden max-w-44 truncate text-sm font-medium text-ink-800 lg:block">
          {user.full_name}
        </span>
        <ChevronDown aria-hidden className="hidden size-4 text-ink-500 lg:block" />
        <span className="sr-only">{t('userMenu.open')}</span>
      </button>
      {open ? (
        <div
          id={panelId}
          ref={panelRef}
          className="absolute end-0 top-full z-40 mt-2 w-[min(18rem,calc(100vw-2rem))] rounded-xl border border-ink-200 bg-white p-2 shadow-overlay motion-safe:animate-pop-in"
        >
          <div className="border-b border-ink-100 px-3 pt-2 pb-3">
            <p className="text-xs text-ink-600">{t('userMenu.signedInAs')}</p>
            <p className="truncate text-sm font-semibold text-ink-900">{user.full_name}</p>
            <p className="truncate text-sm text-ink-600">{user.email}</p>
            <Badge tone="brand" className="mt-2">
              {t(`enum.Role.${user.role}`)}
            </Badge>
          </div>
          <div className="flex flex-col gap-0.5 py-2">
            <Link to="/profile" className={cn(itemClass, 'text-ink-800 hover:bg-ink-100')}>
              <UserRound aria-hidden className="size-5 text-ink-500" />
              {t('nav.myProfile')}
            </Link>
            <div className="px-3 py-1 lg:hidden">
              <LanguageSwitcher className="w-full [&_select]:w-full" />
            </div>
            <button
              type="button"
              onClick={() => void logout()}
              className={cn(itemClass, 'text-danger-700 hover:bg-danger-50')}
            >
              <LogOut aria-hidden className="size-5" />
              {t('nav.logout')}
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
