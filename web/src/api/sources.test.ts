import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();

vi.mock('./client', () => ({
  apiRequest: (...args: unknown[]) => apiRequest(...args),
  ApiError: class ApiError extends Error {},
}));

import { deleteSource, fetchSources, listSources, toSource } from './sources';

const doc = (id: string, overrides: Record<string, unknown> = {}) => ({
  document_id: id,
  canonical_url: `https://example.com/${id}`,
  title: `Doc ${id}`,
  source_type: 'web',
  created_at: '2026-01-02T03:04:05Z',
  updated_at: '2026-02-03T04:05:06Z',
  revision_count: 2,
  ...overrides,
});

const page = (documents: unknown[], total: number, offset = 0) => ({
  documents,
  total,
  limit: 100,
  offset,
});

beforeEach(() => apiRequest.mockReset());

describe('toSource', () => {
  it('maps a backend document to a Source', () => {
    const source = toSource(doc('a') as never);
    expect(source).toMatchObject({
      id: 'a',
      documentId: 'a',
      title: 'Doc a',
      url: 'https://example.com/a',
      status: 'Ready',
      addedDate: '2026-01-02',
      updatedDate: '2026-02-03',
      chunkCount: null,
      revisionCount: 2,
      finalUrl: null,
    });
  });

  it('falls back to the domain when the title is blank or null', () => {
    const blank = toSource(doc('a', { title: '   ' }) as never);
    const none = toSource(doc('a', { title: null }) as never);
    expect(blank.title).toBe(blank.domain);
    expect(none.title).toBe(none.domain);
    expect(blank.title.length).toBeGreaterThan(0);
  });
});

describe('listSources', () => {
  it('requests the documents endpoint with limit and offset', async () => {
    apiRequest.mockResolvedValue(page([doc('a')], 1));
    await listSources(10, 20);
    expect(apiRequest).toHaveBeenCalledWith(
      '/api/v1/mobile/rag/documents?limit=10&offset=20'
    );
  });

  it('rejects a document missing revision_count', async () => {
    const bad: Record<string, unknown> = doc('a');
    delete bad.revision_count;
    apiRequest.mockResolvedValue(page([bad], 1));
    await expect(listSources()).rejects.toThrow();
  });

  it('rejects a negative total', async () => {
    apiRequest.mockResolvedValue(page([], -1));
    await expect(listSources()).rejects.toThrow();
  });
});

describe('fetchSources', () => {
  it('pages until total is reached', async () => {
    apiRequest
      .mockResolvedValueOnce(page([doc('a'), doc('b')], 3))
      .mockResolvedValueOnce(page([doc('c')], 3, 2));
    const sources = await fetchSources();
    expect(sources.map((s) => s.id)).toEqual(['a', 'b', 'c']);
    expect(apiRequest).toHaveBeenCalledTimes(2);
    expect(apiRequest.mock.calls[1][0]).toContain('offset=2');
  });

  it('stops on an empty page even if total is larger', async () => {
    apiRequest.mockResolvedValueOnce(page([], 5));
    expect(await fetchSources()).toEqual([]);
    expect(apiRequest).toHaveBeenCalledTimes(1);
  });
});

describe('deleteSource', () => {
  it('sends DELETE with an encoded id', async () => {
    apiRequest.mockResolvedValue({ document_id: 'a/b', deleted: true });
    await deleteSource('a/b');
    expect(apiRequest).toHaveBeenCalledWith(
      '/api/v1/mobile/rag/documents/a%2Fb',
      { method: 'DELETE' }
    );
  });

  it('throws when the backend reports deleted: false', async () => {
    apiRequest.mockResolvedValue({ document_id: 'a', deleted: false });
    await expect(deleteSource('a')).rejects.toThrow('not deleted');
  });

  it('throws on a malformed delete response', async () => {
    apiRequest.mockResolvedValue({ document_id: 'a', deleted: 'yes' });
    await expect(deleteSource('a')).rejects.toThrow();
  });
});
