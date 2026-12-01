import { QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider } from 'react-router';

import { ToastProvider } from '@/components/ui';
import { AuthProvider } from '@/contexts/AuthContext';
import { queryClient } from '@/services/queryClient';

import { createAppRouter } from './routes';

const router = createAppRouter();

/** Providers: TanStack Query → auth (session + current user) → toasts → router. */
export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <RouterProvider router={router} />
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
