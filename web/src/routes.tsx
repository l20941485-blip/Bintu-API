import { Suspense, lazy, useEffect, useState } from 'react';
import { Navigate, createBrowserRouter } from 'react-router-dom';
import type { Session } from '@supabase/supabase-js';
import { AppShell } from './components/layout/AppShell';
import { ResearchPage } from './pages/ResearchPage';
import { supabase } from './lib/supabase';

const SourceDetailPage = lazy(() =>
  import('./pages/SourceDetailPage').then((m) => ({ default: m.SourceDetailPage }))
);
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage }))
);
const LoginPage = lazy(() =>
  import('./pages/LoginPage').then((m) => ({ default: m.LoginPage }))
);

function RouteFallback() {
  return (
    <div className="flex min-h-[240px] items-center justify-center p-6 text-sm text-slate-500">
      Loading view…
    </div>
  );
}

function ProtectedAppShell() {
  const [session, setSession] = useState<Session | null | undefined>(undefined);

  useEffect(() => {
    let active = true;

    void supabase.auth.getSession().then(({ data }) => {
      if (active) {
        setSession(data.session ?? null);
      }
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!active) {
        return;
      }
      setSession(nextSession ?? null);
    });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  if (session === undefined) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading session…
      </div>
    );
  }

  if (!session) {
    return <Navigate to="/login" replace />;
  }

  return <AppShell />;
}

export const router = createBrowserRouter([
  {
    path: '/login',
    element: (
      <Suspense fallback={<RouteFallback />}>
        <LoginPage />
      </Suspense>
    ),
  },
  {
    element: <ProtectedAppShell />,
    children: [
      {
        path: '/',
        element: <ResearchPage />,
      },
      {
        path: '/sources/:sourceId',
        element: (
          <Suspense fallback={<RouteFallback />}>
            <SourceDetailPage />
          </Suspense>
        ),
      },
      {
        path: '/settings',
        element: (
          <Suspense fallback={<RouteFallback />}>
            <SettingsPage />
          </Suspense>
        ),
      },
    ],
  },
]);
