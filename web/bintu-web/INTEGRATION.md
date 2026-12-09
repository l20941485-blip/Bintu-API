# Integration Guide: Replacing Mocks with the Real Bintu API

This document explains exactly how to replace the mock services in this frontend with calls to the real Bintu backend API.

## Architecture Overview

```
┌─────────────┐       ┌──────────────────┐       ┌──────────────┐
│  Browser    │──────▶│  Backend Proxy   │──────▶│  Bintu API   │
│  (React)    │◀──────│  (Node/Python)   │◀──────│  (External)  │
└─────────────┘       └──────────────────┘       └──────────────┘
```

The browser **never** communicates directly with the Bintu API. All requests go through a backend proxy that:
- Holds API credentials securely
- Validates and sanitizes requests
- Maps errors to frontend-friendly formats

---

## 1. Replace Mock Source Listing

**Current file:** `src/services/mockSourceService.ts`  
**Function:** `fetchSources()`

Replace with:

```typescript
export async function fetchSources(): Promise<Source[]> {
  const response = await fetch('/api/sources');
  if (!response.ok) {
    throw new Error(`Failed to fetch sources: ${response.statusText}`);
  }
  const data = await response.json();
  return sourceListSchema.parse(data); // Validate with Zod
}
```

**Required backend endpoint:** `GET /api/sources`  
**Response shape:** Array of `Source` objects matching `src/types/source.ts`

---

## 2. Replace Mock Source Creation

**Current file:** `src/services/mockSourceService.ts`  
**Function:** `addSource(url: string)`

Replace with:

```typescript
export async function addSource(url: string): Promise<Source> {
  const response = await fetch('/api/sources', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url }),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to add source');
  }
  const data = await response.json();
  return sourceSchema.parse(data);
}
```

**Required backend endpoint:** `POST /api/sources`  
**Request body:** `{ "url": "https://..." }`  
**Response shape:** Single `Source` object with status `Processing`

---

## 3. Replace Mock Source Deletion

**Current file:** `src/services/mockSourceService.ts`  
**Function:** `deleteSource(sourceId: string)`

Replace with:

```typescript
export async function deleteSource(sourceId: string): Promise<void> {
  const response = await fetch(`/api/sources/${sourceId}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    throw new Error('Failed to delete source');
  }
}
```

**Required backend endpoint:** `DELETE /api/sources/:sourceId`

---

## 4. Replace Mock Source Refresh

**Current file:** `src/services/mockSourceService.ts`  
**Function:** `refreshSource(sourceId: string)`

Replace with:

```typescript
export async function refreshSource(sourceId: string): Promise<Source> {
  const response = await fetch(`/api/sources/${sourceId}/refresh`, {
    method: 'POST',
  });
  if (!response.ok) {
    throw new Error('Failed to refresh source');
  }
  const data = await response.json();
  return sourceSchema.parse(data);
}
```

**Required backend endpoint:** `POST /api/sources/:sourceId/refresh`

---

## 5. Replace Mock Question Answering

**Current file:** `src/services/mockAnswerService.ts`  
**Function:** `askSourceQuestion(sourceId, question)`

Replace with:

```typescript
export async function askSourceQuestion(
  sourceId: string,
  question: string
): Promise<AnswerResult> {
  const response = await fetch('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sourceId, question }),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to get answer');
  }
  const data = await response.json();
  return answerResultSchema.parse(data);
}
```

**Required backend endpoint:** `POST /api/ask`  
**Request body:** `{ "sourceId": "...", "question": "..." }`  
**Response shape:** `AnswerResult` object matching `src/types/chat.ts`

---

## 6. Replace Mock Chunk Listing

**Current file:** `src/services/mockSourceService.ts`  
**Function:** `fetchSourceChunks(sourceId)`

Replace with:

```typescript
export async function fetchSourceChunks(sourceId: string): Promise<SourceChunk[]> {
  const response = await fetch(`/api/sources/${sourceId}/chunks`);
  if (!response.ok) {
    throw new Error('Failed to fetch chunks');
  }
  const data = await response.json();
  return chunkListSchema.parse(data);
}
```

**Required backend endpoint:** `GET /api/sources/:sourceId/chunks`

---

## Required Backend Proxy Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/sources` | List all sources |
| POST | `/api/sources` | Add a new source |
| DELETE | `/api/sources/:sourceId` | Delete a source |
| POST | `/api/sources/:sourceId/refresh` | Re-process a source |
| GET | `/api/sources/:sourceId` | Get source details |
| GET | `/api/sources/:sourceId/chunks` | Get source chunks |
| POST | `/api/ask` | Ask a question about a source |

---

## Security Rules

1. **Browser must never receive or store an API key.** All credentials live in the backend proxy.
2. **Backend must validate document IDs** before passing them to the Bintu API. Use UUID format validation.
3. **Backend must validate source URLs** before submitting them for processing.
4. **Backend must sanitize all user input** (questions, URLs) before forwarding.
5. **Rate limiting** should be applied at the proxy level.
6. **Authentication** for the proxy should use session tokens or OAuth, never API keys in the browser.

---

## Required Backend Validation for Document IDs

- Document IDs must be valid UUIDs (v4 format).
- Document IDs must correspond to sources owned by the requesting user.
- Invalid or unauthorized document IDs must return 404 or 403.

---

## Required Error Mapping

The backend proxy should map Bintu API errors to frontend-friendly responses:

| Bintu API Error | Proxy Response | HTTP Status |
|-----------------|----------------|-------------|
| Invalid URL | `{ "message": "Invalid URL format" }` | 400 |
| Source not found | `{ "message": "Source not found" }` | 404 |
| Processing failed | `{ "message": "Source processing failed" }` | 422 |
| Rate limited | `{ "message": "Too many requests" }` | 429 |
| Unauthorized | `{ "message": "Authentication required" }` | 401 |
| Internal error | `{ "message": "An unexpected error occurred" }` | 500 |

---

## Zod Schemas for Response Validation

Add these to `src/lib/validation.ts` for runtime validation of API responses:

```typescript
import { z } from 'zod';

export const sourceSchema = z.object({
  id: z.string(),
  title: z.string(),
  url: z.string().url(),
  domain: z.string(),
  status: z.enum(['Ready', 'Processing', 'Failed']),
  addedDate: z.string(),
  documentId: z.string().nullable(),
  chunkCount: z.number(),
  summary: z.string(),
});

export const sourceListSchema = z.array(sourceSchema);

export const citationSchema = z.object({
  number: z.number(),
  sourceTitle: z.string(),
  sourceUrl: z.string().url(),
  headingPath: z.string(),
  excerpt: z.string(),
});

export const answerResultSchema = z.object({
  answer: z.string(),
  citations: z.array(citationSchema),
  confidence: z.enum(['high', 'medium', 'low']),
  hasRelevantInfo: z.boolean(),
});

export const chunkSchema = z.object({
  index: z.number(),
  headingPath: z.string(),
  excerpt: z.string(),
  tokenCount: z.number(),
});

export const chunkListSchema = z.array(chunkSchema);
```

---

## Migration Checklist

- [ ] Set up backend proxy with required endpoints
- [ ] Replace `fetchSources()` with real API call
- [ ] Replace `addSource()` with real API call
- [ ] Replace `deleteSource()` with real API call
- [ ] Replace `refreshSource()` with real API call
- [ ] Replace `askSourceQuestion()` with real API call
- [ ] Replace `fetchSourceChunks()` with real API call
- [ ] Add Zod response validation to all service functions
- [ ] Implement proper error handling and user-facing error messages
- [ ] Add authentication flow (login/session)
- [ ] Remove `src/mocks/` directory
- [ ] Update `src/services/` to remove mock prefix
- [ ] Test all routes and user flows end-to-end
- [ ] Verify no API keys leak to browser (check network tab)
