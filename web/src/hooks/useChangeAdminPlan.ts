import { useMutation, useQueryClient } from '@tanstack/react-query';
import { changeAdminPlan } from '../api/admin';

export function useChangeAdminPlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: changeAdminPlan,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'plan'] }),
  });
}
