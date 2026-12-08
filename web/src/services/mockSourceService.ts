import type { Source, SourceChunk } from '../types/source';
import * as sourceApi from '../api/sources';

export async function fetchSources(): Promise<Source[]> {
  return sourceApi.fetchSources();
}

export async function addSource(url: string): Promise<Source> {
  return sourceApi.addSource(url);
}

export async function deleteSource(sourceId: string): Promise<void> {
  return sourceApi.deleteSource(sourceId);
}

export async function refreshSource(sourceId: string): Promise<Source> {
  return sourceApi.refreshSource(sourceId);
}

export async function fetchSourceChunks(
  sourceId: string
): Promise<SourceChunk[]> {
  return sourceApi.fetchSourceChunks(sourceId);
}

export async function fetchSourceById(
  sourceId: string
): Promise<Source | null> {
  return sourceApi.fetchSourceById(sourceId);
}
