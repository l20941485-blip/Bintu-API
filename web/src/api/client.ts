import { supabase } from '../lib/supabase';

const API_KEY_STORAGE_KEY = 'bintu_api_key';

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

export interface ApiRequestOptions extends RequestInit {
  apiKey?: string;
  /** Skip any stored API key and use the signed-in session only (admin endpoints). */
  auth?: 'session';
}

const BEARER_TOKEN_STORAGE_KEY = 'bintu_rag_bearer_token';
const USER_EMAIL_STORAGE_KEY = 'bintu_rag_user_email';

export function getStoredBearerToken(): string | null {
  if (typeof window === 'undefined' || !window.localStorage) {
    return null;
  }
  const value = window.localStorage.getItem(BEARER_TOKEN_STORAGE_KEY)?.trim();
  return value || null;
}

export function persistAuthSession(accessToken: string, email?: string): void {
  if (typeof window === 'undefined' || !window.localStorage) {
    return;
  }
  try {
    const trimmedToken = accessToken.trim();
    if (trimmedToken) {
      window.localStorage.setItem(BEARER_TOKEN_STORAGE_KEY, trimmedToken);
    }
    if (typeof email === 'string' && email.trim()) {
      window.localStorage.setItem(USER_EMAIL_STORAGE_KEY, email.trim());
    }
  } catch {
    // ignore storage errors
  }
}

export function clearStoredAuthState(): void {
  if (typeof window === 'undefined') {
    return;
  }
  try {
    window.localStorage?.removeItem(BEARER_TOKEN_STORAGE_KEY);
    window.localStorage?.removeItem(USER_EMAIL_STORAGE_KEY);
    window.localStorage?.removeItem('bintu_rag_threads_v2');
    window.localStorage?.removeItem('bintu_rag_active_thread_v2');
    window.localStorage?.removeItem('bintu_rag_selected_source_v1');
    window.sessionStorage?.removeItem(API_KEY_STORAGE_KEY);
  } catch {
    // ignore storage errors
  }
}

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL?.trim();
  if (configured) {
    return configured.replace(/\/$/, '');
  }
  if (typeof window !== 'undefined' && window.location?.origin) {
    return window.location.origin.replace(/\/$/, '');
  }
  return 'http://127.0.0.1:8000';
}

export function getStoredApiKey(): string | null {
  if (typeof window === 'undefined') {
    return null;
  }
  const value = window.sessionStorage?.getItem(API_KEY_STORAGE_KEY)?.trim();
  return value || null;
}

export function setStoredApiKey(apiKey: string | null): void {
  if (typeof window === 'undefined' || !window.sessionStorage) {
    return;
  }
  if (apiKey && apiKey.trim()) {
    window.sessionStorage.setItem(API_KEY_STORAGE_KEY, apiKey.trim());
  } else {
    window.sessionStorage.removeItem(API_KEY_STORAGE_KEY);
  }
}

async function resolveAuthHeaders(
  explicitApiKey?: string,
  sessionOnly = false
): Promise<Record<string, string>> {
  const apiKey = sessionOnly ? '' : explicitApiKey?.trim() || getStoredApiKey();
  if (apiKey) {
    return { 'X-API-Key': apiKey };
  }

  const { data, error } = await supabase.auth.getSession();
  if (error) {
    throw new ApiError(401, 'Unable to read your sign-in session.');
  }

  const storedBearer =
    typeof window !== 'undefined'
      ? (getStoredBearerToken() || '')
      : '';
  const token = data.session?.access_token || storedBearer;
  if (!token) {
    throw new ApiError(401, 'Authentication required. Sign in or set an API key.');
  }

  return { Authorization: `Bearer ${token}` };
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const { apiKey, auth, headers, ...fetchOptions } = options;
  const authHeaders = await resolveAuthHeaders(apiKey, auth === 'session');
  const url = path.startsWith('http') ? path : `${getApiBaseUrl()}${path}`;

  const isFormData =
    typeof FormData !== 'undefined' && fetchOptions.body instanceof FormData;

  const response = await fetch(url, {
    ...fetchOptions,
    headers: {
      ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
      ...authHeaders,
      ...headers,
    },
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code: string | undefined;

    try {
      const payload = await response.json();
      if (typeof payload?.detail === 'string') {
        message = payload.detail;
      } else if (payload?.detail?.message) {
        message = String(payload.detail.message);
        code = payload.detail.code ? String(payload.detail.code) : undefined;
      } else if (payload?.message) {
        message = String(payload.message);
      }
      if (!code && payload?.code) {
        code = String(payload.code);
      }
    } catch {
      // Keep default status message when body is not JSON
    }

    throw new ApiError(response.status, message, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
