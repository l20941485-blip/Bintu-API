import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  getSession: vi.fn(),
  signOut: vi.fn(),
  clearCache: vi.fn(),
  clearStored: vi.fn(),
  getBearer: vi.fn(),
}));

vi.mock('./supabase', () => ({
  supabase: { auth: { getSession: mocks.getSession, signOut: mocks.signOut } },
}));
vi.mock('./queryClient', () => ({ queryClient: { clear: mocks.clearCache } }));
vi.mock('../api/client', () => ({
  clearStoredAuthState: mocks.clearStored,
  getApiBaseUrl: () => 'http://api.test/',
  getStoredBearerToken: mocks.getBearer,
}));

import { signOutEverywhere } from './signOut';

const fetchMock = vi.fn();
const SIGNOUT_URL = 'http://api.test/api/v1/auth/signout';

function expectLocalStateCleared() {
  expect(mocks.clearStored).toHaveBeenCalledTimes(1);
  expect(mocks.signOut).toHaveBeenCalledTimes(1);
  expect(mocks.clearCache).toHaveBeenCalledTimes(1);
}

beforeEach(() => {
  vi.resetAllMocks();
  mocks.getSession.mockResolvedValue({ data: { session: null } });
  mocks.signOut.mockResolvedValue({});
  mocks.getBearer.mockReturnValue(null);
  fetchMock.mockResolvedValue({ ok: true });
  vi.stubGlobal('fetch', fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('signOutEverywhere', () => {
  it('prefers the Supabase session token over the stored bearer token', async () => {
    mocks.getSession.mockResolvedValue({ data: { session: { access_token: 'sess' } } });
    mocks.getBearer.mockReturnValue('stored');

    await signOutEverywhere();

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      SIGNOUT_URL,
      expect.objectContaining({ method: 'POST', headers: { Authorization: 'Bearer sess' } })
    );
    expectLocalStateCleared();
  });

  it('falls back to the stored bearer token when there is no session', async () => {
    mocks.getBearer.mockReturnValue('stored');

    await signOutEverywhere();

    expect(fetchMock).toHaveBeenCalledWith(
      SIGNOUT_URL,
      expect.objectContaining({ headers: { Authorization: 'Bearer stored' } })
    );
    expectLocalStateCleared();
  });

  it('falls back to the stored token when reading the session throws', async () => {
    mocks.getSession.mockRejectedValue(new Error('boom'));
    mocks.getBearer.mockReturnValue('stored');

    await signOutEverywhere();

    expect(fetchMock).toHaveBeenCalledWith(
      SIGNOUT_URL,
      expect.objectContaining({ headers: { Authorization: 'Bearer stored' } })
    );
    expectLocalStateCleared();
  });

  it('skips the backend call when no token exists but still clears local state', async () => {
    await signOutEverywhere();

    expect(fetchMock).not.toHaveBeenCalled();
    expectLocalStateCleared();
  });

  it('clears local state even when the backend call fails', async () => {
    mocks.getBearer.mockReturnValue('stored');
    fetchMock.mockRejectedValue(new Error('network down'));

    await expect(signOutEverywhere()).resolves.toBeUndefined();
    expectLocalStateCleared();
  });

  it('does not throw when Supabase signOut rejects', async () => {
    mocks.signOut.mockRejectedValue(new Error('supabase down'));

    await expect(signOutEverywhere()).resolves.toBeUndefined();
    expect(mocks.clearStored).toHaveBeenCalledTimes(1);
    expect(mocks.clearCache).toHaveBeenCalledTimes(1);
  });

  it('calls the backend before clearing stored auth state', async () => {
    mocks.getBearer.mockReturnValue('stored');

    await signOutEverywhere();

    expect(fetchMock.mock.invocationCallOrder[0]).toBeLessThan(
      mocks.clearStored.mock.invocationCallOrder[0]
    );
  });
});
