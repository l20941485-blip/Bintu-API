import { clearStoredAuthState, getApiBaseUrl, getStoredBearerToken } from '../api/client';
import { supabase } from './supabase';
import { queryClient } from './queryClient';

const WORKSPACE_KEYS = [
  'bintu_rag_threads_v2',
  'bintu_rag_active_thread_v2',
  'bintu_rag_selected_source_v1',
];

function clearWorkspaceData(): void {
  if (typeof window === 'undefined') return;
  try {
    for (const key of WORKSPACE_KEYS) window.localStorage?.removeItem(key);
  } catch {
    // storage unavailable
  }
  window.dispatchEvent(new Event('bintu:signed-out'));
}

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
  clearWorkspaceData();
}
