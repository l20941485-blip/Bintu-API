import { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import type { Session } from '@supabase/supabase-js';
import type { Source, SourceChunk, SourceIngestOptions } from '../types/source';
import {
  fetchSources,
  ingestSource,
  deleteSource,
  refreshSource,
  fetchSourceChunks,
  fetchSourceById,
  type IngestSourceResponse,
} from '../api/sources';
import { supabase } from '../lib/supabase';

export interface AddSourceVariables {
  url: string;
  options?: SourceIngestOptions;
}

export interface RefreshSourceVariables {
  sourceId: string;
  options?: SourceIngestOptions;
}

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

export function useSources() {
  const session = useSession();

  return useQuery<Source[]>({
    queryKey: ['sources'],
    queryFn: fetchSources,
    enabled: Boolean(session),
    refetchInterval: false,
  });
}

export function useAddSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (
      input: string | AddSourceVariables
    ): Promise<IngestSourceResponse> => {
      const { url, options } =
        typeof input === 'string' ? { url: input, options: undefined } : input;
      return ingestSource(url, options);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}

export function useDeleteSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (sourceId: string): Promise<void> => {
      await deleteSource(sourceId);
    },
    onSuccess: (_data, sourceId) => {
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
      void queryClient.invalidateQueries({ queryKey: ['source', sourceId] });
      void queryClient.invalidateQueries({ queryKey: ['chunks', sourceId] });
    },
  });
}

export function useRefreshSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (
      input: string | RefreshSourceVariables
    ): Promise<Source> => {
      const { sourceId, options } =
        typeof input === 'string'
          ? { sourceId: input, options: undefined }
          : input;
      return refreshSource(sourceId, options);
    },
    onSuccess: (_data, variables) => {
      const sourceId = typeof variables === 'string' ? variables : variables.sourceId;
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
      void queryClient.invalidateQueries({ queryKey: ['source', sourceId] });
      void queryClient.invalidateQueries({ queryKey: ['chunks', sourceId] });
    },
  });
}

export function useSourceDetail(sourceId: string) {
  const session = useSession();

  return useQuery<Source | null>({
    queryKey: ['source', sourceId],
    queryFn: () => fetchSourceById(sourceId),
    enabled: Boolean(session) && Boolean(sourceId),
  });
}

export function useSourceChunks(sourceId: string) {
  const session = useSession();

  return useQuery<SourceChunk[]>({
    queryKey: ['chunks', sourceId],
    queryFn: () => fetchSourceChunks(sourceId),
    enabled: Boolean(session) && Boolean(sourceId),
  });
}
