import { useEffect, useState } from 'react';
import { Navigate, createBrowserRouter } from 'react-router-dom';
import type { Session } from '@supabase/supabase-js';
import { AppShell } from './components/layout/AppShell';
import { ResearchPage } from './pages/ResearchPage';
import { SourceDetailPage } from './pages/SourceDetailPage';
import { SettingsPage } from './pages/SettingsPage';
import { LoginPage } from './pages/LoginPage';
import { supabase } from './lib/supabase';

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
      if (active) {
        setSession(nextSession ?? null);
      }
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
    element: <LoginPage />,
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
        element: <SourceDetailPage />,
      },
      {
        path: '/settings',
        element: <SettingsPage />,
      },
    ],
  },
]);
