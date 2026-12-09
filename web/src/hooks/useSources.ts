import { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import type { Session } from '@supabase/supabase-js';
import type { Source, SourceChunk } from '../types/source';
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
    onSuccess: (_data, sourceId) => {
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
      void queryClient.invalidateQueries({ queryKey: ['source', sourceId] });
      void queryClient.invalidateQueries({ queryKey: ['chunks', sourceId] });
    },
  });
}

export function useRefreshSource() {
  const queryClient = useQueryClient();
  const session = useSession();

  return useMutation({
    mutationFn: async (sourceId: string): Promise<Source> => {
      if (!session) {
        throw new Error('Sign in to refresh a source.');
      }

      return refreshSource(sourceId);
    },
    onSuccess: (_data, sourceId) => {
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
