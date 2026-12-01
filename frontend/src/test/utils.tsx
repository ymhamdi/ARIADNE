/**
 * Test helpers for every workstream.
 *
 *   renderWithProviders(<DocumentsPage />, {
 *     route: '/patient/documents', path: '/patient/documents',
 *     auth: { status: 'authenticated', user: makeUser() },
 *   });
 *
 * Mock the API with `vi.mock('@/services/api/documents', …)` or by passing an `adapter` to the
 * functions under test; nothing reaches the network in jsdom.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router';
import { vi } from 'vitest';

import { ToastProvider } from '@/components/ui';
import { AuthContext, type AuthContextValue } from '@/contexts/AuthContext';
import { homePathFor } from '@/contexts/roles';

export function createTestQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: Infinity },
      mutations: { retry: false },
    },
  });
}

/** AuthContext value with spies; anonymous unless `user` / `status` are given. */
export function fakeAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  const user = overrides.user ?? null;
  return {
    status: user ? 'authenticated' : 'anonymous',
    user,
    logoutReason: null,
    sessionError: null,
    login: vi.fn(async () => {
      throw new Error('login() not mocked');
    }),
    register: vi.fn(async () => {
      throw new Error('register() not mocked');
    }),
    logout: vi.fn(async () => undefined),
    refreshUser: vi.fn(async () => undefined),
    hasRole: (...roles) => user !== null && roles.includes(user.role),
    homePath: user ? homePathFor(user.role) : '/',
    ...overrides,
  };
}

export interface RenderWithProvidersOptions {
  /** Initial URL. */
  route?: string;
  /** Route pattern of `ui` (ignored when `routes` is given). */
  path?: string;
  /** Full route table instead of a single route rendering `ui`. */
  routes?: RouteObject[];
  auth?: Partial<AuthContextValue>;
  queryClient?: QueryClient;
}

export function renderWithProviders(
  ui: ReactElement,
  {
    route = '/',
    path = '*',
    routes,
    auth,
    queryClient = createTestQueryClient(),
  }: RenderWithProvidersOptions = {},
) {
  const authValue = fakeAuth(auth);
  const router = createMemoryRouter(routes ?? [{ path, element: ui }], {
    initialEntries: [route],
  });
  const result = render(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={authValue}>
        <ToastProvider>
          <RouterProvider router={router} />
        </ToastProvider>
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
  return { ...result, router, queryClient, auth: authValue };
}
