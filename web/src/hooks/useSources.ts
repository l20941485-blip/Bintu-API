import { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import type { Session } from '@supabase/supabase-js';
import type { Source, SourceStatus } from '../types/source';
import {
  listSources,
  ingestSource,
  deleteSource,
  refreshSource,
} from '../api/knowledge';
import type {
  KnowledgeDocument,
  IngestSourceResponse,
} from '../api/knowledge';
import { supabase } from '../lib/supabase';

function useSession(): Session | null {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<Session | null>(null);

  useEffect(() => {
    let active = true;

    void supabase.auth.getSession().then(({ data }) => {
      if (active) {
        setSession(data.session ?? null);
      }
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      if (!active) {
        return;
      }
      setSession(nextSession ?? null);
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
      void queryClient.invalidateQueries({ queryKey: ['source'] });
      void queryClient.invalidateQueries({ queryKey: ['chunks'] });
    });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, [queryClient]);

  return session;
}

function deriveDomain(rawUrl: string | undefined): string {
  if (!rawUrl) {
    return 'local';
  }
  try {
    return new URL(rawUrl).hostname;
  } catch {
    return rawUrl;
  }
}

function normalizeStatus(rawStatus: unknown): SourceStatus {
  if (typeof rawStatus !== 'string') {
    return 'Ready';
  }
  const lower = rawStatus.toLowerCase();
  if (lower === 'processing' || lower === 'pending') {
    return 'Processing';
  }
  if (lower === 'failed' || lower === 'error') {
    return 'Failed';
  }
  return 'Ready';
}

function toSource(document: KnowledgeDocument): Source {
  const url =
    typeof document.url === 'string'
      ? document.url
      : typeof document.canonical_url === 'string'
        ? document.canonical_url
        : '';
  const id =
    typeof document.id === 'string'
      ? document.id
      : typeof document.document_id === 'string'
        ? document.document_id
        : '';
  const chunkCount =
    typeof document.chunk_count === 'number'
      ? document.chunk_count
      : typeof document.revision_count === 'number'
        ? document.revision_count
        : 0;

  return {
    id,
    title:
      typeof document.title === 'string' && document.title.trim()
        ? document.title
        : url || 'Untitled source',
    url,
    domain: deriveDomain(url),
    status: normalizeStatus(document.status),
    addedDate:
      typeof document.created_at === 'string'
        ? document.created_at
        : new Date().toISOString(),
    documentId: id || null,
    chunkCount,
    summary: typeof document.summary === 'string' ? document.summary : '',
  };
}

export function useSources() {
  const session = useSession();

  return useQuery<Source[]>({
    queryKey: ['sources'],
    queryFn: async () => {
      const result = await listSources();
      return result.documents.map(toSource);
    },
    enabled: Boolean(session),
    refetchInterval: false,
  });
}

export function useAddSource() {
  const queryClient = useQueryClient();
  const session = useSession();

  return useMutation({
    mutationFn: async (url: string): Promise<IngestSourceResponse> => {
      if (!session) {
        throw new Error('Sign in to add a source.');
      }

      return ingestSource(url);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}

export function useDeleteSource() {
  const queryClient = useQueryClient();
  const session = useSession();

  return useMutation({
    mutationFn: async (sourceId: string): Promise<void> => {
      if (!session) {
        throw new Error('Sign in to delete a source.');
      }

      await deleteSource(sourceId);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}

export function useRefreshSource() {
  const queryClient = useQueryClient();
  const session = useSession();

  return useMutation({
    mutationFn: async (sourceId: string): Promise<unknown> => {
      if (!session) {
        throw new Error('Sign in to refresh a source.');
      }

      return refreshSource(sourceId);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}

export function useSourceDetail(sourceId: string) {
  const session = useSession();

  return useQuery<Source | null>({
    queryKey: ['source', sourceId],
    queryFn: async () => {
      const result = await listSources();
      const document = result.documents.find(
        (item) => item.id === sourceId || item.document_id === sourceId,
      );
      return document ? toSource(document) : null;
    },
    enabled: Boolean(session) && Boolean(sourceId),
  });
}

export function useSourceChunks(sourceId: string) {
  const session = useSession();

  return useQuery({
    queryKey: ['chunks', sourceId],
    queryFn: async () => {
      const result = await listSources();
      const document = result.documents.find(
        (item) => item.id === sourceId || item.document_id === sourceId,
      );
      return document ? [] : [];
    },
    enabled: Boolean(session) && Boolean(sourceId),
  });
}
