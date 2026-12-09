import { Suspense, lazy, useEffect, useState } from 'react';
import { createBrowserRouter } from 'react-router-dom';
import type { Session } from '@supabase/supabase-js';
import { AppShell } from './components/layout/AppShell';
import { FloorPanel } from './components/FloorPanel';
import { WorkspacePage } from './pages/WorkspacePage';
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

const BEARER_TOKEN_KEY = 'bintu_rag_bearer_token';

function hasStoredBearerToken(): boolean {
  try {
    return Boolean((localStorage.getItem(BEARER_TOKEN_KEY) || '').trim());
  } catch {
    return false;
  }
}

function RouteFallback() {
  return (
    <div className="flex min-h-[240px] items-center justify-center p-6 text-sm text-slate-500">
      Loading Bintu…
    </div>
  );
}

function RequireAuth({ children }: { children: React.ReactNode }) {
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
            localStorage.setItem(BEARER_TOKEN_KEY, data.session.access_token);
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
          localStorage.setItem(BEARER_TOKEN_KEY, nextSession.access_token);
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

  if (session === undefined && !hasToken) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white text-sm text-slate-500 dark:bg-slate-950">
        Loading Bintu session…
      </div>
    );
  }

  // Open directly to the app shell; sign in via /login or account actions when needed.

  return <>{children}</>;
}

function ProtectedAppShell() {
  return (
    <RequireAuth>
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
        path: '/floor',
        element: <FloorPanel />,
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
