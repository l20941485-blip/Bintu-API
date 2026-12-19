import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const getSession = vi.fn();

vi.mock('../lib/supabase', () => ({
  supabase: { auth: { getSession: (...args: unknown[]) => getSession(...args) } },
}));

import { ApiError, apiRequest } from './client';

const BEARER_KEY = 'bintu_rag_bearer_token';
const API_KEY = 'bintu_api_key';

function fakeStorage() {
  const map = new Map<string, string>();
  return {
    getItem: (k: string) => (map.has(k) ? map.get(k)! : null),
    setItem: (k: string, v: string) => void map.set(k, v),
    removeItem: (k: string) => void map.delete(k),
  };
}

let local: ReturnType<typeof fakeStorage>;
let session: ReturnType<typeof fakeStorage>;
const fetchMock = vi.fn();

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });

const sentHeaders = () =>
  (fetchMock.mock.calls[0][1] as { headers: Record<string, string> }).headers;

beforeEach(() => {
  local = fakeStorage();
  session = fakeStorage();
  vi.stubGlobal('window', {
    localStorage: local,
    sessionStorage: session,
    location: { origin: 'http://app.test' },
  });
  vi.stubGlobal('fetch', fetchMock);
  vi.stubEnv('VITE_API_BASE_URL', '');
  getSession.mockReset();
  fetchMock.mockReset();
  getSession.mockResolvedValue({ data: { session: null }, error: null });
  fetchMock.mockResolvedValue(json({ ok: true }));
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('apiRequest auth headers', () => {
  it('prefers an explicit apiKey over everything else', async () => {
    session.setItem(API_KEY, 'stored-key');
    local.setItem(BEARER_KEY, 'stored-bearer');
    getSession.mockResolvedValue({ data: { session: { access_token: 'sb' } }, error: null });
    await apiRequest('/x', { apiKey: 'explicit' });
    expect(sentHeaders()['X-API-Key']).toBe('explicit');
    expect(sentHeaders().Authorization).toBeUndefined();
    expect(getSession).not.toHaveBeenCalled();
  });

  it('uses the stored API key before any session token', async () => {
    session.setItem(API_KEY, 'stored-key');
    getSession.mockResolvedValue({ data: { session: { access_token: 'sb' } }, error: null });
    await apiRequest('/x');
    expect(sentHeaders()['X-API-Key']).toBe('stored-key');
    expect(sentHeaders().Authorization).toBeUndefined();
  });

  it('prefers the Supabase token over the stored bearer token', async () => {
    local.setItem(BEARER_KEY, 'stored-bearer');
    getSession.mockResolvedValue({ data: { session: { access_token: 'sb' } }, error: null });
    await apiRequest('/x');
    expect(sentHeaders().Authorization).toBe('Bearer sb');
  });

  it('falls back to the stored bearer token', async () => {
    local.setItem(BEARER_KEY, 'stored-bearer');
    await apiRequest('/x');
    expect(sentHeaders().Authorization).toBe('Bearer stored-bearer');
  });

  it('throws a 401 ApiError and skips fetch when no credentials exist', async () => {
    await expect(apiRequest('/x')).rejects.toMatchObject({ status: 401 });
    await expect(apiRequest('/x')).rejects.toBeInstanceOf(ApiError);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('throws a 401 ApiError when reading the Supabase session fails', async () => {
    getSession.mockResolvedValue({ data: { session: null }, error: new Error('boom') });
    await expect(apiRequest('/x')).rejects.toMatchObject({ status: 401 });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('lets caller headers override auth and defaults', async () => {
    await apiRequest('/x', {
      apiKey: 'k',
      headers: { 'X-API-Key': 'override', 'Content-Type': 'text/plain' },
    });
    expect(sentHeaders()['X-API-Key']).toBe('override');
    expect(sentHeaders()['Content-Type']).toBe('text/plain');
  });
});

describe('apiRequest URL handling', () => {
  it('uses VITE_API_BASE_URL without a trailing slash', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.test/');
    await apiRequest('/v1/ping', { apiKey: 'k' });
    expect(fetchMock.mock.calls[0][0]).toBe('https://api.test/v1/ping');
  });

  it('falls back to window origin when no base URL is configured', async () => {
    await apiRequest('/v1/ping', { apiKey: 'k' });
    expect(fetchMock.mock.calls[0][0]).toBe('http://app.test/v1/ping');
  });

  it('passes absolute URLs through untouched', async () => {
    await apiRequest('https://other.test/a', { apiKey: 'k' });
    expect(fetchMock.mock.calls[0][0]).toBe('https://other.test/a');
  });
});

describe('apiRequest responses', () => {
  it('returns parsed JSON on success', async () => {
    fetchMock.mockResolvedValue(json({ hello: 'world' }));
    await expect(apiRequest('/x', { apiKey: 'k' })).resolves.toEqual({ hello: 'world' });
  });

  it('returns undefined on 204', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(apiRequest('/x', { apiKey: 'k' })).resolves.toBeUndefined();
  });

  it('uses a string detail as the error message', async () => {
    fetchMock.mockResolvedValue(json({ detail: 'Nope' }, 400));
    await expect(apiRequest('/x', { apiKey: 'k' })).rejects.toMatchObject({
      status: 400,
      message: 'Nope',
    });
  });

  it('reads message and code from an object detail', async () => {
    fetchMock.mockResolvedValue(json({ detail: { message: 'Bad', code: 'E_BAD' } }, 422));
    await expect(apiRequest('/x', { apiKey: 'k' })).rejects.toMatchObject({
      status: 422,
      message: 'Bad',
      code: 'E_BAD',
    });
  });

  it('reads top-level message and code', async () => {
    fetchMock.mockResolvedValue(json({ message: 'Top', code: 'E_TOP' }, 409));
    await expect(apiRequest('/x', { apiKey: 'k' })).rejects.toMatchObject({
      status: 409,
      message: 'Top',
      code: 'E_TOP',
    });
  });

  it('falls back to a status message for non-JSON error bodies', async () => {
    fetchMock.mockResolvedValue(new Response('<html>', { status: 502 }));
    await expect(apiRequest('/x', { apiKey: 'k' })).rejects.toMatchObject({
      status: 502,
      message: 'Request failed (502)',
    });
  });
});
