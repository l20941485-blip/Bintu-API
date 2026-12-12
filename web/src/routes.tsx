import { Suspense, lazy, useEffect, useState } from 'react';
import { Navigate, createBrowserRouter } from 'react-router-dom';
import type { Session } from '@supabase/supabase-js';
import { AppShell } from './components/layout/AppShell';
import { WorkspacePage } from './pages/WorkspacePage';
import { getStoredBearerToken, persistAuthSession } from './api/client';
import { supabase } from './lib/supabase';
import { resolveAuthGate } from './lib/authGate';

const SourceDetailPage = lazy(() =>
  import('./pages/SourceDetailPage').then((m) => ({ default: m.SourceDetailPage }))
);
const SettingsPage = lazy(() =>
  import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage }))
);
const LoginPage = lazy(() =>
  import('./pages/LoginPage').then((m) => ({ default: m.LoginPage }))
);

function hasStoredBearerToken(): boolean {
  return Boolean(getStoredBearerToken());
}

function RouteFallback() {
  return (
    <div className="flex min-h-[240px] items-center justify-center p-6 text-sm text-slate-500">
      Loading Bintu…
    </div>
  );
}

function RequireAuth({
  children,
  requireSignIn = false,
}: {
  children: React.ReactNode;
  requireSignIn?: boolean;
}) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const [hasToken, setHasToken] = useState<boolean>(() => hasStoredBearerToken());

  useEffect(() => {
    let active = true;

    const syncToken = () => {
      if (active) {
        setHasToken(hasStoredBearerToken());
      }
    };

    void supabase.auth.getSession().then(({ data }) => {
      if (active) {
        setSession(data.session ?? null);
        if (data.session?.access_token) {
          try {
            persistAuthSession(data.session.access_token);
          } catch {
            // ignore storage errors
          }
        }
        syncToken();
      }
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!active) return;
      setSession(nextSession ?? null);
      if (nextSession?.access_token) {
        try {
          persistAuthSession(nextSession.access_token);
        } catch {
          // ignore storage errors
        }
      }
      syncToken();
    });

    window.addEventListener('storage', syncToken);
    return () => {
      active = false;
      subscription.unsubscribe();
      window.removeEventListener('storage', syncToken);
    };
  }, []);

  const gate = resolveAuthGate({ requireSignIn, session, hasToken });

  if (gate === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white text-sm text-slate-500 dark:bg-slate-950">
        Loading Bintu session…
      </div>
    );
  }

  if (gate === 'redirect') {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

function ProtectedAppShell() {
  return (
    <RequireAuth requireSignIn>
      <AppShell />
    </RequireAuth>
  );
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
    path: '/',
    element: (
      <RequireAuth>
        <WorkspacePage />
      </RequireAuth>
    ),
  },
  {
    path: '/workspace',
    element: (
      <RequireAuth>
        <WorkspacePage />
      </RequireAuth>
    ),
  },
  {
    element: <ProtectedAppShell />,
    children: [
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
