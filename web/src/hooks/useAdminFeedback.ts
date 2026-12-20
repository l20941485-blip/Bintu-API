import { useQuery, useQueryClient } from '@tanstack/react-query';
import { getAdminFeedback, submitAdminFeedback, type FeedbackInput } from '../api/admin';

const KEY = ['admin', 'feedback'];

export function useAdminFeedback() {
  const queryClient = useQueryClient();
  const list = useQuery({ queryKey: KEY, queryFn: getAdminFeedback });
  const submit = async (input: FeedbackInput) => {
    await submitAdminFeedback(input);
    await queryClient.invalidateQueries({ queryKey: KEY });
  };
  return { list, submit };
}
