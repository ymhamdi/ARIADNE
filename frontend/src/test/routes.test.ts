import type { RouteObject } from 'react-router';
import { describe, expect, it } from 'vitest';

import { routes } from '@/routes';

function lazyObjects(list: RouteObject[], out: unknown[] = []): unknown[] {
  for (const route of list) {
    if (route.lazy) out.push(route.lazy);
    if (route.children) lazyObjects(route.children, out);
  }
  return out;
}

describe('routes', () => {
  // React Router clears each loaded key of a `lazy` object in place. A shared object broke
  // /patient/preparations/new → /patient/preparations/:id after saving a draft, and
  // /doctor → /caregiver after a re-login in the same tab (E2E QA, 2026-12-01).
  it('gives every lazy route its own lazy object', () => {
    const lazies = lazyObjects(routes);
    expect(lazies.length).toBeGreaterThan(20);
    expect(new Set(lazies).size).toBe(lazies.length);
  });
});
