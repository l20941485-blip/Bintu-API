import { AcceptInvitePage, CaptureInviteToken } from './pages/AcceptInvitePage';
import { Suspense, lazy, useEffect, useState } from 'react';
import { Navigate, createBrowserRouter } from 'react-router-dom';
import type { Session } from '@supabase/supabase-js';
import { AppShell } from './components/layout/AppShell';
import { WorkspacePage } from './pages/WorkspacePage';
import { HelpLayout } from './pages/help/HelpLayout';
import { HelpCenterPage } from './pages/help/HelpCenterPage';
import { GettingStartedPage } from './pages/help/GettingStartedPage';
import { DataPage } from './pages/data/DataPage';
import { getStoredBearerToken, persistAuthSession } from './api/client';
import { supabase } from './lib/supabase';
import { resolveAuthGate } from './lib/authGate';

const SourceDetailPage = lazy(() =>
  import('./pages/SourceDetailPage').then((m) => ({ default: m.SourceDetailPage }))
);

const KeysPage = lazy(() =>
  import('./pages/admin/KeysPage').then((m) => ({ default: m.KeysPage }))
);
const UsagePage = lazy(() =>
  import('./pages/admin/UsagePage').then((m) => ({ default: m.UsagePage }))
);
const PlanPage = lazy(() =>
  import('./pages/admin/PlanPage').then((m) => ({ default: m.PlanPage }))
);
const MembersPage = lazy(() =>
  import('./pages/admin/MembersPage').then((m) => ({ default: m.MembersPage }))
);
const RequestsPage = lazy(() =>
  import('./pages/admin/RequestsPage').then((m) => ({ default: m.RequestsPage }))
);
const FeedbackPage = lazy(() =>
  import('./pages/admin/FeedbackPage').then((m) => ({ default: m.FeedbackPage }))
);
const PrivacyPage = lazy(() =>
  import('./pages/admin/PrivacyPage').then((m) => ({ default: m.PrivacyPage }))
);
const PrivacyPolicyPage = lazy(() =>
  import('./pages/legal/PrivacyPolicyPage').then((m) => ({ default: m.PrivacyPolicyPage }))
);
const TermsPage = lazy(() =>
  import('./pages/legal/TermsPage').then((m) => ({ default: m.TermsPage }))
);
const SubprocessorsPage = lazy(() =>
  import('./pages/legal/SubprocessorsPage').then((m) => ({ default: m.SubprocessorsPage }))
);
const SecurityPage = lazy(() =>
  import('./pages/legal/SecurityPage').then((m) => ({ default: m.SecurityPage }))
);

const LandingPage = lazy(() => import('./pages/LandingPage'));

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
    return <Navigate to="/app" replace />;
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
    element: <Navigate to="/app" replace />,
  },
  {
    path: '/settings',
    element: <Navigate to="/app" replace />,
  },
  {
    path: '/',
    element: (
      <Suspense fallback={<RouteFallback />}>
        <LandingPage />
      </Suspense>
    ),
  },
  {
    path: '/app',
    element: <WorkspacePage />,
  },
  {
    path: '/help',
    element: <HelpLayout />,
    children: [
      { index: true, element: <HelpCenterPage /> },
      { path: 'getting-started', element: <GettingStartedPage /> },
    ],
  },
  {
    path: '/data',
    element: (
      <RequireAuth requireSignIn>
        <DataPage />
      </RequireAuth>
    ),
  },
  {
    path: '/workspace',
    element: <Navigate to="/app" replace />,
  },
  {
    path: '/invite',
    element: (
      <CaptureInviteToken>
        <RequireAuth requireSignIn>
          <AcceptInvitePage />
        </RequireAuth>
      </CaptureInviteToken>
    ),
  },
  {
    path: '/admin/keys',
    element: (
      <RequireAuth requireSignIn>
        <Suspense fallback={<RouteFallback />}>
          <KeysPage />
        </Suspense>
      </RequireAuth>
    ),
  },
  {
    path: '/admin/usage',
    element: (
      <RequireAuth requireSignIn>
        <Suspense fallback={<RouteFallback />}>
          <UsagePage />
        </Suspense>
      </RequireAuth>
    ),
  },
  {
    path: '/admin/plan',
    element: (
      <RequireAuth requireSignIn>
        <Suspense fallback={<RouteFallback />}>
          <PlanPage />
        </Suspense>
      </RequireAuth>
    ),
  },
  {
    path: '/admin/members',
    element: (
      <RequireAuth requireSignIn>
        <Suspense fallback={<RouteFallback />}>
          <MembersPage />
        </Suspense>
      </RequireAuth>
    ),
  },
  {
    path: '/admin/requests',
    element: (
      <RequireAuth requireSignIn>
        <Suspense fallback={<RouteFallback />}>
          <RequestsPage />
        </Suspense>
      </RequireAuth>
    ),
  },
  {
    path: '/admin/feedback',
    element: (
      <RequireAuth requireSignIn>
        <Suspense fallback={<RouteFallback />}>
          <FeedbackPage />
        </Suspense>
      </RequireAuth>
    ),
  },
  {
    path: '/admin/privacy',
    element: (
      <RequireAuth requireSignIn>
        <Suspense fallback={<RouteFallback />}>
          <PrivacyPage />
        </Suspense>
      </RequireAuth>
    ),
  },
  {
    path: '/privacy',
    element: (
      <Suspense fallback={<RouteFallback />}>
        <PrivacyPolicyPage />
      </Suspense>
    ),
  },
  {
    path: '/terms',
    element: (
      <Suspense fallback={<RouteFallback />}>
        <TermsPage />
      </Suspense>
    ),
  },
  {
    path: '/subprocessors',
    element: (
      <Suspense fallback={<RouteFallback />}>
        <SubprocessorsPage />
      </Suspense>
    ),
  },
  {
    path: '/security',
    element: (
      <Suspense fallback={<RouteFallback />}>
        <SecurityPage />
      </Suspense>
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
    ],
  },
]);
