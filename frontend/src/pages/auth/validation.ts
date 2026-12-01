import { useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { z } from 'zod';

/**
 * Field rules shared by the login, registration and profile forms. Zod messages are `auth`
 * i18n keys ("validation.*"), translated at render time by useFieldError().
 */
export const PASSWORD_MIN_LENGTH = 10;
/** bcrypt limit: the backend counts bytes, not characters. */
export const PASSWORD_MAX_BYTES = 72;

export function utf8Length(value: string): number {
  return new TextEncoder().encode(value).length;
}

export const emailField = z
  .string()
  .trim()
  .min(1, 'validation.emailRequired')
  .pipe(z.email('validation.emailInvalid'));

/** 10–72 characters (≤ 72 bytes), at least one letter and one digit. */
export const newPasswordField = z
  .string()
  .min(PASSWORD_MIN_LENGTH, 'validation.passwordMin')
  .refine((value) => utf8Length(value) <= PASSWORD_MAX_BYTES, 'validation.passwordMax')
  .refine((value) => /\p{L}/u.test(value), 'validation.passwordLetter')
  .refine((value) => /\d/.test(value), 'validation.passwordDigit');

export const fullNameField = z
  .string()
  .trim()
  .min(2, 'validation.fullNameMin')
  .max(120, 'validation.fullNameMax');

const PHONE_PATTERN = /^\+?[\d\s().-]{6,20}$/;

/** Optional phone number ("" allowed). */
export const phoneField = z
  .string()
  .trim()
  .refine((value) => value === '' || PHONE_PATTERN.test(value), 'validation.phoneInvalid');

/** Translates zod message keys; server messages (already French) are returned unchanged. */
export function useFieldError(): (
  message: string | undefined,
  values?: Record<string, unknown>,
) => string | undefined {
  const { t } = useTranslation('auth');
  return useCallback(
    (message, values) => {
      if (!message) return undefined;
      return message.startsWith('validation.') ? t(message, values ?? {}) : message;
    },
    [t],
  );
}
