import {
  ArrowRight,
  BookOpenCheck,
  CircleCheck,
  Compass,
  Database,
  FlaskConical,
  HeartHandshake,
  LayoutDashboard,
  ListChecks,
  Server,
  ShieldCheck,
  ShieldPlus,
  Sparkles,
  Unplug,
  UserRound,
  Waypoints,
  type LucideIcon,
} from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';

import {
  Badge,
  cn,
  ProvenanceBadge,
  SafetyNotice,
  SyntheticDataBadge,
  useDocumentTitle,
  VerificationBadge,
} from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';

import { DemoAccountsCard, showDemoAccounts } from './DemoAccountsCard';

const heroLink =
  'inline-flex h-12 items-center justify-center gap-2 rounded-lg px-6 text-base font-semibold transition-colors';

function FlowStep({
  index,
  title,
  icon: Icon,
  children,
}: {
  index: number;
  title: string;
  icon: LucideIcon;
  children: ReactNode;
}) {
  return (
    <li className="group/step relative flex gap-4 pb-6 last:pb-0">
      <div className="flex flex-col items-center">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-700 ring-1 ring-brand-200">
          <Icon aria-hidden className="size-[1.125rem]" />
        </span>
        <span aria-hidden className="mt-2 w-px flex-1 bg-ink-200 group-last/step:hidden" />
      </div>
      <div className="min-w-0 flex-1 pt-1">
        <p className="text-sm font-semibold text-ink-900">
          <span className="sr-only">{index}. </span>
          {title}
        </p>
        <div className="mt-2 flex flex-col gap-2 text-sm text-ink-700">{children}</div>
      </div>
    </li>
  );
}

function NavigatorFlowCard() {
  const { t } = useTranslation();
  return (
    <figure className="rounded-2xl bg-white p-5 text-ink-900 shadow-overlay sm:p-6">
      <figcaption className="mb-5 flex items-center justify-between gap-3">
        <span className="text-base font-semibold">{t('landing.flow.title')}</span>
        <SyntheticDataBadge variant="short" />
      </figcaption>
      <ol>
        <FlowStep index={1} title={t('landing.flow.step1Title')} icon={UserRound}>
          <p className="rounded-lg bg-ink-50 px-3 py-2 text-ink-800 italic">
            {t('landing.flow.step1Example')}
          </p>
          <ProvenanceBadge origin="patient" className="self-start" />
        </FlowStep>
        <FlowStep index={2} title={t('landing.flow.step2Title')} icon={Sparkles}>
          <div className="flex flex-wrap gap-1.5">
            <Badge tone="neutral" size="md">
              {t('landing.flow.criteriaService')}
            </Badge>
            <Badge tone="neutral" size="md">
              {t('landing.flow.criteriaLocation')}
            </Badge>
            <Badge tone="neutral" size="md">
              {t('landing.flow.criteriaPreference')}
            </Badge>
          </div>
          <ProvenanceBadge origin="ai" className="self-start" />
        </FlowStep>
        <FlowStep index={3} title={t('landing.flow.step3Title')} icon={Database}>
          <p className="leading-relaxed">{t('landing.flow.step3Body')}</p>
          <div className="flex flex-wrap gap-1.5">
            <VerificationBadge kind="center" status="verified" />
            <VerificationBadge kind="center" status="unverified" />
            <VerificationBadge kind="center" status="synthetic_demo" />
          </div>
        </FlowStep>
      </ol>
      <p className="mt-4 border-t border-ink-100 pt-3 text-xs text-ink-600">
        {t('landing.flow.caption')}
      </p>
    </figure>
  );
}

function AreaCard({
  icon: Icon,
  badge,
  title,
  intro,
  points,
}: {
  icon: LucideIcon;
  badge: string;
  title: string;
  intro: string;
  points: string[];
}) {
  return (
    <article className="flex flex-col rounded-2xl border border-ink-200 bg-white p-6 shadow-card sm:p-8">
      <div className="flex items-center gap-3">
        <span className="flex size-12 items-center justify-center rounded-xl bg-brand-900 text-mint-300">
          <Icon aria-hidden className="size-6" />
        </span>
        <Badge tone="brand">{badge}</Badge>
      </div>
      <h3 className="mt-5 text-xl font-semibold text-brand-900 sm:text-2xl">{title}</h3>
      <p className="mt-2 text-base text-ink-600">{intro}</p>
      <ul className="mt-5 flex flex-col gap-3">
        {points.map((point) => (
          <li key={point} className="flex gap-3 text-[0.9375rem] leading-relaxed text-ink-800">
            <CircleCheck aria-hidden className="mt-0.5 size-5 shrink-0 text-success" />
            <span>{point}</span>
          </li>
        ))}
      </ul>
    </article>
  );
}

const SAFE_AI_ITEMS: { key: string; icon: LucideIcon }[] = [
  { key: 'local', icon: Server },
  { key: 'closed', icon: ListChecks },
  { key: 'quotes', icon: BookOpenCheck },
  { key: 'noDecision', icon: ShieldCheck },
  { key: 'explicit', icon: Unplug },
];

/** Public landing page: pitch of the two areas, AI safety, safety notice, calls to action. */
export default function LandingPage() {
  const { t } = useTranslation();
  const { status, homePath } = useAuth();
  useDocumentTitle(t('landing.metaTitle'));
  const authenticated = status === 'authenticated';

  const trust: { icon: LucideIcon; text: string }[] = [
    { icon: FlaskConical, text: t('landing.trust.synthetic') },
    { icon: Server, text: t('landing.trust.localAi') },
    { icon: ShieldPlus, text: t('landing.trust.notDevice') },
  ];

  return (
    <>
      <section className="surface-dark relative overflow-hidden bg-brand-900 text-white">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(60rem_30rem_at_85%_-10%,rgb(159_224_203/0.18),transparent_60%),radial-gradient(40rem_24rem_at_-10%_110%,rgb(19_127_128/0.45),transparent_60%)]"
        />
        <div className="relative mx-auto grid max-w-6xl gap-12 px-4 py-14 sm:px-6 sm:py-20 lg:grid-cols-[1.05fr_0.95fr] lg:items-center lg:px-8 lg:py-24">
          <div>
            <p className="text-sm font-semibold tracking-wide text-mint-300">
              {t('landing.eyebrow')}
            </p>
            <h1 className="mt-4 text-4xl leading-tight font-semibold tracking-tight sm:text-5xl">
              {t('landing.title')}
            </h1>
            <p className="mt-5 max-w-xl text-lg leading-relaxed text-white/85">
              {t('landing.lead')}
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              {authenticated ? (
                <Link
                  to={homePath}
                  className={cn(heroLink, 'bg-mint-300 text-brand-900 hover:bg-mint-200')}
                >
                  <LayoutDashboard aria-hidden className="size-5" />
                  {t('landing.ctaSpace')}
                </Link>
              ) : (
                <>
                  <Link
                    to="/register"
                    className={cn(heroLink, 'bg-mint-300 text-brand-900 hover:bg-mint-200')}
                  >
                    {t('landing.ctaRegister')}
                    <ArrowRight aria-hidden className="size-5 rtl:-scale-x-100" />
                  </Link>
                  <Link
                    to="/login"
                    className={cn(
                      heroLink,
                      'text-white ring-1 ring-white/45 ring-inset hover:bg-white/10',
                    )}
                  >
                    {t('landing.ctaLogin')}
                  </Link>
                </>
              )}
            </div>
            <ul className="mt-8 flex flex-col gap-2 text-sm text-white/85 sm:flex-row sm:flex-wrap sm:gap-x-6">
              {trust.map(({ icon: Icon, text }) => (
                <li key={text} className="flex items-center gap-2">
                  <Icon aria-hidden className="size-4 text-mint-300" />
                  {text}
                </li>
              ))}
            </ul>
          </div>
          <NavigatorFlowCard />
        </div>
      </section>

      <section aria-labelledby="areas-title" className="bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-2xl">
            <h2
              id="areas-title"
              className="text-3xl font-semibold tracking-tight text-brand-900 sm:text-4xl"
            >
              {t('landing.areas.title')}
            </h2>
            <p className="mt-3 text-lg text-ink-600">{t('landing.areas.subtitle')}</p>
          </div>
          <div className="mt-10 grid gap-6 lg:grid-cols-2">
            <AreaCard
              icon={Compass}
              badge={t('landing.areas.access.badge')}
              title={t('landing.areas.access.title')}
              intro={t('landing.areas.access.intro')}
              points={[
                t('landing.areas.access.criteria'),
                t('landing.areas.access.directory'),
                t('landing.areas.access.reasons'),
                t('landing.areas.access.availability'),
              ]}
            />
            <AreaCard
              icon={HeartHandshake}
              badge={t('landing.areas.continuity.badge')}
              title={t('landing.areas.continuity.title')}
              intro={t('landing.areas.continuity.intro')}
              points={[
                t('landing.areas.continuity.documents'),
                t('landing.areas.continuity.preparation'),
                t('landing.areas.continuity.followup'),
                t('landing.areas.continuity.sharing'),
              ]}
            />
          </div>
        </div>
      </section>

      <section aria-labelledby="safe-ai-title" className="border-y border-ink-200 bg-ink-50">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <div className="max-w-2xl">
            <h2
              id="safe-ai-title"
              className="text-3xl font-semibold tracking-tight text-brand-900 sm:text-4xl"
            >
              {t('landing.safeAi.title')}
            </h2>
            <p className="mt-3 text-lg text-ink-600">{t('landing.safeAi.subtitle')}</p>
          </div>
          <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {SAFE_AI_ITEMS.map(({ key, icon: Icon }) => (
              <li key={key} className="rounded-xl border border-ink-200 bg-white p-5 shadow-card">
                <span className="flex size-10 items-center justify-center rounded-lg bg-ai-50 text-ai">
                  <Icon aria-hidden className="size-5" />
                </span>
                <h3 className="mt-4 text-base font-semibold text-ink-900">
                  {t(`landing.safeAi.${key}.title`)}
                </h3>
                <p className="mt-1 text-sm leading-relaxed text-ink-600">
                  {t(`landing.safeAi.${key}.body`)}
                </p>
              </li>
            ))}
            <li className="rounded-xl border border-ink-200 bg-white p-5 shadow-card">
              <span className="flex size-10 items-center justify-center rounded-lg bg-ai-50 text-ai">
                <Waypoints aria-hidden className="size-5" />
              </span>
              <h3 className="mt-4 text-base font-semibold text-ink-900">
                {t('landing.safeAi.origin.title')}
              </h3>
              <p className="mt-1 text-sm leading-relaxed text-ink-600">
                {t('landing.safeAi.origin.body')}
              </p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                <ProvenanceBadge origin="patient" />
                <ProvenanceBadge origin="document" />
                <ProvenanceBadge origin="consultation" />
                <ProvenanceBadge origin="clinician" />
                <ProvenanceBadge origin="ai" />
                <SyntheticDataBadge />
              </div>
            </li>
          </ul>
        </div>
      </section>

      <section aria-label={t('safety.label')} className="bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-14 sm:px-6 lg:px-8">
          <SafetyNotice variant="prominent" />
          {showDemoAccounts() ? <DemoAccountsCard /> : null}
        </div>
      </section>
    </>
  );
}
