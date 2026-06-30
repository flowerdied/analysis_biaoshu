import { useQuery } from '@tanstack/react-query';
import { getAnalysis } from '@/api/client';

export function useAnalysis(taskId: string | undefined) {
  return useQuery({
    queryKey: ['analysis', taskId],
    queryFn: () => getAnalysis(taskId!),
    enabled: !!taskId,
  });
}
