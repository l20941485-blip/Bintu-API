import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import type { Source } from '../types/source';
import * as sourceService from '../services/mockSourceService';

export function useSources() {
  const query = useQuery<Source[]>({
    queryKey: ['sources'],
    queryFn: sourceService.fetchSources,
    refetchInterval: 3000,
  });

  return query;
}

export function useAddSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (url: string) => sourceService.addSource(url),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}

export function useDeleteSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (sourceId: string) => sourceService.deleteSource(sourceId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}

export function useRefreshSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (sourceId: string) => sourceService.refreshSource(sourceId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}

export function useSourceDetail(sourceId: string) {
  return useQuery<Source | null>({
    queryKey: ['source', sourceId],
    queryFn: () => sourceService.fetchSourceById(sourceId),
    enabled: !!sourceId,
  });
}

export function useSourceChunks(sourceId: string) {
  return useQuery({
    queryKey: ['chunks', sourceId],
    queryFn: () => sourceService.fetchSourceChunks(sourceId),
    enabled: !!sourceId,
  });
}
