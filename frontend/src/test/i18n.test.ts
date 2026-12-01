import { describe, expect, it } from 'vitest';

import i18n, { DEFAULT_LANGUAGE, setLanguage } from '@/i18n';

function flattenKeys(tree: unknown, prefix = ''): string[] {
  if (typeof tree !== 'object' || tree === null) return [prefix];
  return Object.entries(tree).flatMap(([key, value]) =>
    flattenKeys(value, prefix ? `${prefix}.${key}` : key),
  );
}

describe('i18n', () => {
  it('uses French by default', () => {
    expect(DEFAULT_LANGUAGE).toBe('fr');
    expect(i18n.language).toBe('fr');
    expect(document.documentElement.lang).toBe('fr');
    expect(document.documentElement.dir).toBe('ltr');
    expect(i18n.t('nav.dashboard')).toBe('Tableau de bord');
    expect(i18n.t('auth:login.submit')).toBe('Se connecter');
  });

  it('discovers the namespace files automatically', () => {
    for (const lng of ['fr', 'en', 'ar']) {
      expect(i18n.hasResourceBundle(lng, 'common')).toBe(true);
      expect(i18n.hasResourceBundle(lng, 'auth')).toBe(true);
    }
  });

  it('translates every French key of common and auth into English', () => {
    for (const ns of ['common', 'auth']) {
      const fr = flattenKeys(i18n.getResourceBundle('fr', ns));
      const en = new Set(flattenKeys(i18n.getResourceBundle('en', ns)));
      expect(fr.filter((key) => !en.has(key))).toEqual([]);
    }
  });

  it('switches <html> to dir="rtl" for Arabic and falls back to French', async () => {
    await setLanguage('ar', { persist: false });
    expect(document.documentElement.lang).toBe('ar');
    expect(document.documentElement.dir).toBe('rtl');
    expect(i18n.t('nav.dashboard')).toBe('لوحة القيادة');
    expect(i18n.t('safety.emergency')).toBe('Urgence : 190 (SAMU)');

    await setLanguage('fr', { persist: false });
    expect(document.documentElement.dir).toBe('ltr');
    expect(document.documentElement.lang).toBe('fr');
  });
});
