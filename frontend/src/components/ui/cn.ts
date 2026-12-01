import { clsx, type ClassValue } from 'clsx';

/** Joins class names (strings, arrays, `{class: condition}` objects); falsy values are dropped. */
export function cn(...inputs: ClassValue[]): string {
  return clsx(inputs);
}

/** Shared look of text inputs, textareas and selects (16 px text avoids iOS zoom on focus). */
export const controlClasses = cn(
  'block w-full min-h-11 rounded-lg border border-ink-400 bg-white px-3 py-2 text-base text-ink-900',
  'shadow-xs transition-colors placeholder:text-ink-500 hover:border-ink-500',
  'focus-visible:border-brand-600 focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-brand-600',
  'disabled:cursor-not-allowed disabled:bg-ink-100 disabled:text-ink-500',
  'aria-invalid:border-danger aria-invalid:focus-visible:outline-danger',
);
