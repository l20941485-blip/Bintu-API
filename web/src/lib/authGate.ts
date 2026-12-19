import type { Session } from '@supabase/supabase-js';

export type AuthGateDecision = 'loading' | 'redirect' | 'allow';

export function resolveAuthGate({
  requireSignIn,
  session,
  hasToken,
}: {
  requireSignIn: boolean;
  session: Session | null | undefined;
  hasToken: boolean;
}): AuthGateDecision {
  if (session === undefined && !hasToken) return 'loading';
  if (requireSignIn && !session && !hasToken) return 'redirect';
  return 'allow';
}
