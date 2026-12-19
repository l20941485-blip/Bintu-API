import { beforeEach, describe, expect, it, vi } from 'vitest';

const apiRequest = vi.fn();

vi.mock('./client', () => ({
  apiRequest: (...args: unknown[]) => apiRequest(...args),
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
}));

import { ApiError } from './client';
import { describeUploadError, uploadSource } from './sources';

const uploadResponse = {
  document_id: 'd1',
  revision_id: 'r1',
  chunk_count: 1,
  chunks: [{ chunk_id: 'c1', chunk_index: 0, chunk_sha256: 'x' }],
  filename: 'policy.pdf',
  format: 'pdf',
  byte_count: 10,
  sha256: 'abc',
  page_count: 1,
  sheet_count: null,
  truncated: false,
};

beforeEach(() => apiRequest.mockReset());

describe('uploadSource', () => {
  it('posts multipart form data to the upload route', async () => {
    apiRequest.mockResolvedValue(uploadResponse);
    const file = new File(['hello'], 'policy.pdf');

    const result = await uploadSource(file, { title: ' Policy ' });

    const [path, options] = apiRequest.mock.calls[0];
    expect(path).toBe('/api/v1/rag/documents/upload');
    expect(options.method).toBe('POST');
    expect(options.body).toBeInstanceOf(FormData);
    expect((options.body as FormData).get('file')).toBe(file);
    expect((options.body as FormData).get('title')).toBe('Policy');
    expect(result.chunk_count).toBe(1);
  });

  it('omits blank title and collection', async () => {
    apiRequest.mockResolvedValue(uploadResponse);
    await uploadSource(new File(['x'], 'a.csv'), { title: '  ' });
    const body = apiRequest.mock.calls[0][1].body as FormData;
    expect(body.has('title')).toBe(false);
    expect(body.has('collection_id')).toBe(false);
  });

  it('rejects a malformed response', async () => {
    apiRequest.mockResolvedValue({ document_id: 'd1' });
    await expect(uploadSource(new File(['x'], 'a.csv'))).rejects.toThrow(/Invalid upload response/);
  });
});

describe('describeUploadError', () => {
  it.each([
    [413, /too large/i],
    [415, /not supported/i],
    [422, /no readable text/i],
    [429, /too many/i],
  ])('maps status %i to a friendly message', (status, pattern) => {
    expect(describeUploadError(new ApiError(status, 'raw'))).toMatch(pattern);
  });

  it('falls back to the server message for other statuses', () => {
    expect(describeUploadError(new ApiError(400, 'Bad file name'))).toBe('Bad file name');
  });

  it('handles non-API errors', () => {
    expect(describeUploadError(new Error('boom'))).toBe('boom');
    expect(describeUploadError('x')).toBe('Upload failed.');
  });
});
