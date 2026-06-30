import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { listTasks, deleteTask } from '@/api/client';

export function useTasks(page = 1, limit = 20, q = '') {
  return useQuery({ queryKey: ['tasks', page, limit, q], queryFn: () => listTasks(page, limit, q) });
}

export function useDeleteTask() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (taskId: string) => deleteTask(taskId), onSuccess: () => qc.invalidateQueries({ queryKey: ['tasks'] }) });
}
