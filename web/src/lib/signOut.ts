import { clearStoredAuthState, getApiBaseUrl, getStoredBearerToken } from '../api/client';
import { supabase } from './supabase';
import { queryClient } from './queryClient';

export async function signOutEverywhere(): Promise<void> {
  let token: string | null = null;
  try {
    const { data } = await supabase.auth.getSession();
    token = data.session?.access_token ?? null;
  } catch {
    // fall through to the stored token
  }
  token = token ?? getStoredBearerToken() ?? null;

  if (token) {
    const base = getApiBaseUrl().replace(/\/+$/, '');
    try {
      await fetch(`${base}/api/v1/auth/signout`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        signal: AbortSignal.timeout(5000),
      });
    } catch {
      // best effort; local state is cleared regardless
    }
  }

  clearStoredAuthState();
  await supabase.auth.signOut().catch(() => {});
  queryClient.clear();
}
