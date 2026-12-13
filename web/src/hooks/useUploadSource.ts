import { useMutation, useQueryClient } from '@tanstack/react-query';
import { uploadSource, type UploadSourceResponse } from '../api/sources';

export interface UploadSourceVariables {
  file: File;
  title?: string;
  collectionId?: string;
}

export function useUploadSource() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ file, ...options }: UploadSourceVariables): Promise<UploadSourceResponse> =>
      uploadSource(file, options),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['sources'] });
    },
  });
}
