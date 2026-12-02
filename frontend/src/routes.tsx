/**
 * All routes of docs/ARCHITECTURE.md §9.1 (React Router 8, data router, lazy-loaded pages).
 *
 * Guards: <RequireAuth /> (signed in) wraps the AppShell; nested <RequireAuth roles={[…]} /> keep
 * each space to its role (a wrong role is sent to its own home). /login and /register sit behind
 * <GuestOnly /> (a signed-in user goes to their space). Every page file default-exports its
 * component and is loaded on first visit.
 */
import { createBrowserRouter, type RouteObject } from 'react-router';
import type { ComponentType } from 'react';

import { AppShell } from '@/components/layout/AppShell';
import { GuestOnly } from '@/components/layout/GuestOnly';
import { PublicLayout } from '@/components/layout/PublicLayout';
import { RequireAuth } from '@/components/layout/RequireAuth';
import { RootLayout } from '@/components/layout/RootLayout';
import { RouteErrorBoundary } from '@/components/layout/RouteErrorBoundary';
import { LoadingState } from '@/components/ui';

interface PageModule {
  default: ComponentType;
}

/**
 * Lazy page: code-split, loaded before the navigation completes. Every route needs its OWN object:
 * React Router clears each loaded key of a `lazy` object in place, so an object shared by two routes
 * leaves the second one without a component (blank "page not found" until a full reload).
 */
function page(load: () => Promise<PageModule>) {
  return { Component: async () => (await load()).default };
}

const preparationEditor = () => page(() => import('./pages/patient/PreparationEditorPage'));
const granteeDashboard = () => page(() => import('./pages/shared/GranteeDashboardPage'));

export const routes: RouteObject[] = [
  {
    element: <RootLayout />,
    errorElement: <RouteErrorBoundary />,
    hydrateFallbackElement: <LoadingState fullPage />,
    children: [
      {
        element: <PublicLayout />,
        children: [
          { index: true, lazy: page(() => import('./pages/public/LandingPage')) },
          {
            element: <GuestOnly />,
            children: [
              { path: 'login', lazy: page(() => import('./pages/auth/LoginPage')) },
              { path: 'register', lazy: page(() => import('./pages/auth/RegisterPage')) },
            ],
          },
        ],
      },
      {
        element: <RequireAuth />,
        children: [
          {
            element: <AppShell />,
            children: [
              // Any signed-in role
              { path: 'directory', lazy: page(() => import('./pages/shared/DirectoryPage')) },
              { path: 'profile', lazy: page(() => import('./pages/shared/ProfilePage')) },
              {
                element: <RequireAuth roles={['patient']} />,
                children: [
                  {
                    path: 'patient',
                    lazy: page(() => import('./pages/patient/PatientDashboardPage')),
                  },
                  {
                    path: 'patient/navigator',
                    lazy: page(() => import('./pages/patient/NavigatorPage')),
                  },
                  {
                    path: 'patient/documents',
                    lazy: page(() => import('./pages/patient/DocumentsPage')),
                  },
                  {
                    path: 'patient/documents/:documentId',
                    lazy: page(() => import('./pages/patient/DocumentDetailPage')),
                  },
                  {
                    path: 'patient/preparations',
                    lazy: page(() => import('./pages/patient/PreparationsPage')),
                  },
                  { path: 'patient/preparations/new', lazy: preparationEditor() },
                  { path: 'patient/preparations/:preparationId', lazy: preparationEditor() },
                  { path: 'patient/care', lazy: page(() => import('./pages/patient/CarePage')) },
                  {
                    path: 'patient/sharing',
                    lazy: page(() => import('./pages/patient/SharingPage')),
                  },
                ],
              },
              {
                element: <RequireAuth roles={['doctor']} />,
                children: [{ path: 'doctor', lazy: granteeDashboard() }],
              },
              {
                element: <RequireAuth roles={['caregiver']} />,
                children: [{ path: 'caregiver', lazy: granteeDashboard() }],
              },
              {
                element: <RequireAuth roles={['doctor', 'caregiver']} />,
                children: [
                  {
                    path: 'shared/patients/:patientId',
                    lazy: page(() => import('./pages/shared/SharedPatientPage')),
                  },
                  {
                    path: 'shared/documents/:documentId',
                    lazy: page(() => import('./pages/shared/SharedDocumentPage')),
                  },
                ],
              },
              {
                element: <RequireAuth roles={['admin']} />,
                children: [
                  { path: 'admin', lazy: page(() => import('./pages/admin/AdminDashboardPage')) },
                  {
                    path: 'admin/users',
                    lazy: page(() => import('./pages/admin/AdminUsersPage')),
                  },
                  {
                    path: 'admin/centers',
                    lazy: page(() => import('./pages/admin/AdminCentersPage')),
                  },
                  {
                    path: 'admin/audit',
                    lazy: page(() => import('./pages/admin/AdminAuditPage')),
                  },
                ],
              },
            ],
          },
        ],
      },
      { path: '*', lazy: page(() => import('./pages/NotFoundPage')) },
    ],
  },
];

export function createAppRouter() {
  return createBrowserRouter(routes);
}
