import { Ellipsis } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, Outlet, useLocation } from 'react-router';

import { AIStatusIndicator, cn, Drawer, Logo, SafetyNotice } from '@/components/ui';
import { useCurrentUser } from '@/contexts/AuthContext';
import { homePathFor } from '@/contexts/roles';
import type { Role } from '@/types/api';

import { LanguageSwitcher } from './LanguageSwitcher';
import { isNavItemActive, NAV_BY_ROLE, splitMobileNav, type NavItem } from './navigation';
import { SkipLink } from './SkipLink';
import { UserMenu } from './UserMenu';

interface NavProps {
  items: NavItem[];
  pathname: string;
}

function Sidebar({ items, pathname, role }: NavProps & { role: Role }) {
  const { t } = useTranslation();
  return (
    <aside className="surface-dark fixed inset-y-0 start-0 z-30 hidden w-64 flex-col bg-brand-900 text-white lg:flex">
      <div className="flex h-16 shrink-0 items-center px-5">
        <Link to={homePathFor(role)} aria-label={t('app.homeLink')} className="rounded-lg">
          <Logo tone="dark" size="sm" />
        </Link>
      </div>
      <p className="px-6 pt-4 pb-2 text-xs font-semibold tracking-wider text-mint-300 uppercase">
        {t(`space.${role}`)}
      </p>
      <nav aria-label={t('nav.mainLabel')} className="flex-1 overflow-y-auto px-3 pb-6">
        <ul className="flex flex-col gap-1">
          {items.map((item) => {
            const active = isNavItemActive(item, pathname);
            const Icon = item.icon;
            return (
              <li key={item.to}>
                <Link
                  to={item.to}
                  aria-current={active ? 'page' : undefined}
                  className={cn(
                    'relative flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors',
                    active
                      ? 'bg-white/12 text-white before:absolute before:inset-y-2 before:start-0 before:w-1 before:rounded-full before:bg-mint-300'
                      : 'text-white/80 hover:bg-white/8 hover:text-white',
                  )}
                >
                  <Icon
                    aria-hidden
                    className={cn('size-5 shrink-0', active ? 'text-mint-300' : 'text-white/65')}
                  />
                  {t(item.labelKey)}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <p className="border-t border-white/10 px-6 py-4 text-xs leading-relaxed text-white/75">
        {t('app.prototype')} · {t('footer.data')}
      </p>
    </aside>
  );
}

function TopBar({ role }: { role: Role }) {
  const { t } = useTranslation();
  const showAiStatus = role === 'patient' || role === 'admin';
  return (
    <header className="sticky top-0 z-20 border-b border-ink-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <Link
            to={homePathFor(role)}
            aria-label={t('app.homeLink')}
            className="rounded-lg lg:hidden"
          >
            <Logo size="sm" />
          </Link>
          <p className="hidden text-sm font-semibold text-ink-700 lg:block">{t(`space.${role}`)}</p>
        </div>
        <div className="flex items-center gap-2">
          {showAiStatus ? (
            <>
              <span className="sm:hidden">
                <AIStatusIndicator compact />
              </span>
              <span className="hidden sm:inline-flex">
                <AIStatusIndicator />
              </span>
            </>
          ) : null}
          <LanguageSwitcher className="hidden lg:inline-flex" />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}

function BottomNav({ items, pathname }: NavProps) {
  const { t } = useTranslation();
  const [moreOpen, setMoreOpen] = useState(false);
  const { primary, overflow } = splitMobileNav(items);
  const primaryPaths = new Set(primary.map((item) => item.to));
  const moreActive = items.some(
    (item) => !primaryPaths.has(item.to) && isNavItemActive(item, pathname),
  );
  const tabClass = (active: boolean) =>
    cn(
      'flex min-h-16 w-full flex-col items-center justify-center gap-1 px-1 text-xs font-semibold transition-colors',
      active ? 'text-brand-700' : 'text-ink-600 hover:text-ink-900',
    );
  const pillClass = (active: boolean) =>
    cn('flex h-7 w-12 items-center justify-center rounded-full', active && 'bg-brand-100');

  return (
    <>
      <nav
        aria-label={t('nav.mobileLabel')}
        className="fixed inset-x-0 bottom-0 z-30 border-t border-ink-200 bg-white pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        <ul className="mx-auto flex max-w-xl">
          {primary.map((item) => {
            const active = isNavItemActive(item, pathname);
            const Icon = item.icon;
            return (
              <li key={item.to} className="min-w-0 flex-1">
                <Link
                  to={item.to}
                  aria-current={active ? 'page' : undefined}
                  className={tabClass(active)}
                >
                  <span aria-hidden className={pillClass(active)}>
                    <Icon className="size-5" />
                  </span>
                  <span className="max-w-full truncate">{t(item.shortLabelKey)}</span>
                </Link>
              </li>
            );
          })}
          {overflow ? (
            <li className="min-w-0 flex-1">
              <button
                type="button"
                aria-haspopup="dialog"
                aria-expanded={moreOpen}
                onClick={() => setMoreOpen(true)}
                className={tabClass(moreActive)}
              >
                <span aria-hidden className={pillClass(moreActive)}>
                  <Ellipsis className="size-5" />
                </span>
                <span>{t('nav.more')}</span>
              </button>
            </li>
          ) : null}
        </ul>
      </nav>
      <Drawer
        open={moreOpen}
        onClose={() => setMoreOpen(false)}
        title={t('nav.moreTitle')}
        side="bottom"
      >
        <ul className="flex flex-col gap-1 p-3">
          {items.map((item) => {
            const active = isNavItemActive(item, pathname);
            const Icon = item.icon;
            return (
              <li key={item.to}>
                <Link
                  to={item.to}
                  aria-current={active ? 'page' : undefined}
                  onClick={() => setMoreOpen(false)}
                  className={cn(
                    'flex min-h-12 items-center gap-3 rounded-lg px-3 text-base font-medium',
                    active ? 'bg-brand-50 text-brand-800' : 'text-ink-800 hover:bg-ink-100',
                  )}
                >
                  <Icon
                    aria-hidden
                    className={cn('size-5', active ? 'text-brand-600' : 'text-ink-500')}
                  />
                  {t(item.labelKey)}
                </Link>
              </li>
            );
          })}
        </ul>
      </Drawer>
    </>
  );
}

/**
 * Signed-in layout. Desktop: dark-teal sidebar (role navigation) + top bar (AI status, language,
 * account menu). Phone: top bar + bottom navigation (≤ 5 items, "Plus" drawer for the rest).
 * The safety notice is shown on every signed-in screen.
 */
export function AppShell() {
  const user = useCurrentUser();
  const { pathname } = useLocation();
  const items = NAV_BY_ROLE[user.role];
  return (
    <div className="min-h-dvh bg-ink-50">
      <SkipLink />
      <Sidebar items={items} pathname={pathname} role={user.role} />
      <div className="flex min-h-dvh flex-col lg:ps-64">
        <TopBar role={user.role} />
        <SafetyNotice variant="banner" />
        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto w-full max-w-6xl flex-1 px-4 pt-6 pb-28 outline-none sm:px-6 lg:px-8 lg:pt-8 lg:pb-12"
        >
          <Outlet />
        </main>
      </div>
      <BottomNav items={items} pathname={pathname} />
    </div>
  );
}
