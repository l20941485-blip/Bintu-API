import type { Source, SourceChunk } from '../types/source';
import { mockSources, mockChunks } from '../mocks/sources';

let sources = [...mockSources];

function generateUUID(): string {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function getDomain(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export async function fetchSources(): Promise<Source[]> {
  await new Promise((resolve) => setTimeout(resolve, 600));
  return [...sources];
}

export async function addSource(url: string): Promise<Source> {
  await new Promise((resolve) => setTimeout(resolve, 300));

  const newSource: Source = {
    id: `src-${Date.now()}`,
    title: getDomain(url),
    url,
    domain: getDomain(url),
    status: 'Processing',
    addedDate: new Date().toISOString().split('T')[0],
    documentId: null,
    chunkCount: 0,
    summary: '',
  };

  sources = [...sources, newSource];

  // Simulate processing delay
  setTimeout(() => {
    sources = sources.map((s) =>
      s.id === newSource.id
        ? {
            ...s,
            status: 'Ready' as const,
            documentId: generateUUID(),
            chunkCount: Math.floor(Math.random() * 10) + 3,
            title: getDomain(url),
            summary: `Content from ${getDomain(url)} has been processed and indexed.`,
          }
        : s
    );
  }, 2000);

  return newSource;
}

export async function deleteSource(sourceId: string): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 300));
  sources = sources.filter((s) => s.id !== sourceId);
}

export async function refreshSource(sourceId: string): Promise<Source> {
  await new Promise((resolve) => setTimeout(resolve, 1500));
  const source = sources.find((s) => s.id === sourceId);
  if (!source) {
    throw new Error('Source not found');
  }
  return {
    ...source,
    status: 'Ready',
    chunkCount: source.chunkCount || Math.floor(Math.random() * 10) + 3,
    documentId: source.documentId || generateUUID(),
  };
}

export async function fetchSourceChunks(sourceId: string): Promise<SourceChunk[]> {
  await new Promise((resolve) => setTimeout(resolve, 400));
  return mockChunks[sourceId] || [];
}

export async function fetchSourceById(sourceId: string): Promise<Source | null> {
  await new Promise((resolve) => setTimeout(resolve, 300));
  return sources.find((s) => s.id === sourceId) || null;
}
