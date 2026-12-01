// Registers the jest-dom matchers (toBeInTheDocument, toHaveAccessibleDescription…) on Vitest's
// expect — jest-dom v8 + Vitest 5 entry point.
import '@testing-library/jest-dom/vitest';
// Same i18n instance as the app (French by default).
import '@/i18n';

import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// Vitest globals are off, so Testing Library cannot register its automatic cleanup.
afterEach(() => {
  cleanup();
  window.sessionStorage.clear();
  window.localStorage.clear();
});

// jsdom does not implement scrolling (used by react-router's <ScrollRestoration>).
window.scrollTo = (() => undefined) as typeof window.scrollTo;
