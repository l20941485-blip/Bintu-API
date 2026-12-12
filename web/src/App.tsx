import { RouterProvider } from 'react-router-dom';
import { useEffect } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from './lib/queryClient';
import { supabase } from './lib/supabase';
import { ToastProvider } from './components/common/Toast';
import { router } from './routes';

export function App() {
  useEffect(() => {
    let lastUserId: string | null | undefined;
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      const userId = session?.user?.id ?? null;
      if (event === 'SIGNED_OUT' || (lastUserId !== undefined && userId !== lastUserId)) {
        queryClient.clear();
      }
      lastUserId = userId;
    });
    return () => data.subscription.unsubscribe();
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </QueryClientProvider>
  );
}
