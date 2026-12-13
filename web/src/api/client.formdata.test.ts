import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../lib/supabase', () => ({
  supabase: {
    auth: {
      getSession: vi.fn().mockResolvedValue({
        data: { session: { access_token: 'tok' } },
        error: null,
      }),
    },
  },
}));

import { apiRequest } from './client';

afterEach(() => vi.unstubAllGlobals());

function stubFetch() {
  const fetchMock = vi.fn().mockResolvedValue(new Response('{"ok":true}', { status: 200 }));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('apiRequest content type', () => {
  it('leaves the content type unset for FormData so the browser adds the boundary', async () => {
    const fetchMock = stubFetch();
    await apiRequest('/x', { method: 'POST', body: new FormData() });
    const headers = fetchMock.mock.calls[0][1].headers as Record<string, string>;
    expect(headers).not.toHaveProperty('Content-Type');
    expect(headers.Authorization).toBe('Bearer tok');
  });

  it('keeps the JSON content type for string bodies', async () => {
    const fetchMock = stubFetch();
    await apiRequest('/x', { method: 'POST', body: '{}' });
    const headers = fetchMock.mock.calls[0][1].headers as Record<string, string>;
    expect(headers['Content-Type']).toBe('application/json');
  });
});
