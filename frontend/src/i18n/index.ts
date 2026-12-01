/**
 * i18n — i18next + react-i18next.
 *
 * HOW TO ADD TRANSLATIONS (for every workstream):
 *   1. Create `src/i18n/locales/<lng>/<namespace>.json` (lng = fr | en | ar), e.g.
 *      `locales/fr/documents.json`. Nothing to register: every JSON file matching
 *      `./locales/<lng>/<namespace>.json` is discovered at build time by `import.meta.glob` below
 *      and loaded eagerly as namespace `<namespace>` of language `<lng>`.
 *   2. Use it: `const { t } = useTranslation('documents'); t('list.title')`, or reach another
 *      namespace with a prefix: `t('common:actions.save')`.
 *   3. French is the reference language and must be complete. English and Arabic are optional per
 *      key: a missing key falls back to French (`fallbackLng: 'fr'`), then to the `common`
 *      namespace (`fallbackNS`).
 *
 * Language: default French; the user's choice from the language switcher is remembered in
 * localStorage. `<html lang>` and `<html dir>` follow the active language (Arabic → dir="rtl").
 * Arabic is a beta: only navigation labels are translated for now.
 */
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import { LANGUAGES, type Language } from '@/types/api';

export const DEFAULT_LANGUAGE: Language = 'fr';
export const SUPPORTED_LANGUAGES = LANGUAGES;
const STORAGE_KEY = 'wassel.language';

type TranslationTree = { [key: string]: string | TranslationTree };
type ResourceTree = Record<string, Record<string, TranslationTree>>;

const modules = import.meta.glob<{ default: TranslationTree }>('./locales/*/*.json', {
  eager: true,
});

function buildResources(): { resources: ResourceTree; namespaces: string[] } {
  const resources: ResourceTree = {};
  const namespaces = new Set<string>();
  for (const [path, module] of Object.entries(modules)) {
    const match = /\.\/locales\/([^/]+)\/([^/]+)\.json$/.exec(path);
    if (!match) continue;
    const [, lng, ns] = match;
    if (!lng || !ns) continue;
    resources[lng] ??= {};
    resources[lng][ns] = module.default;
    namespaces.add(ns);
  }
  return { resources, namespaces: [...namespaces].sort() };
}

export function isSupportedLanguage(value: unknown): value is Language {
  return typeof value === 'string' && (SUPPORTED_LANGUAGES as readonly string[]).includes(value);
}

function readStoredLanguage(): Language | null {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return isSupportedLanguage(stored) ? stored : null;
  } catch {
    return null;
  }
}

/** True when the user picked a language on this device (the switcher wins over the profile). */
export function hasStoredLanguage(): boolean {
  return readStoredLanguage() !== null;
}

function applyDocumentLanguage(lng: string): void {
  if (typeof document === 'undefined') return;
  const language = isSupportedLanguage(lng) ? lng : DEFAULT_LANGUAGE;
  document.documentElement.lang = language;
  document.documentElement.dir = i18n.dir(language);
}

/** Changes the UI language and remembers it on this device. */
export async function setLanguage(lng: Language, options: { persist?: boolean } = {}) {
  if (options.persist ?? true) {
    try {
      window.localStorage.setItem(STORAGE_KEY, lng);
    } catch {
      // Storage unavailable (private mode): the choice lasts for this page only.
    }
  }
  await i18n.changeLanguage(lng);
}

/** Active language, narrowed to the supported list. */
export function currentLanguage(): Language {
  const lng = i18n.resolvedLanguage ?? i18n.language;
  return isSupportedLanguage(lng) ? lng : DEFAULT_LANGUAGE;
}

/** BCP 47 locale used for dates and numbers. */
export function localeFor(lng: string = currentLanguage()): string {
  switch (lng) {
    case 'en':
      return 'en-GB';
    case 'ar':
      return 'ar-TN';
    default:
      return 'fr-FR';
  }
}

const { resources, namespaces } = buildResources();

void i18n.use(initReactI18next).init({
  resources,
  ns: namespaces,
  defaultNS: 'common',
  fallbackNS: 'common',
  lng: readStoredLanguage() ?? DEFAULT_LANGUAGE,
  fallbackLng: DEFAULT_LANGUAGE,
  supportedLngs: [...SUPPORTED_LANGUAGES],
  load: 'languageOnly',
  // Resources are bundled: initialise synchronously so the first render is already translated.
  initAsync: false,
  interpolation: { escapeValue: false },
  returnNull: false,
  react: { useSuspense: false },
});

applyDocumentLanguage(i18n.language);
i18n.on('languageChanged', applyDocumentLanguage);

export default i18n;
