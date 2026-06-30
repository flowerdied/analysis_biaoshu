import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { listDimensions, createDimension, updateDimension, deleteDimension } from '@/api/client';
import type { DimensionCreate, DimensionUpdate } from '@/types';

export function useDimensions(source = '') {
  return useQuery({ queryKey: ['dimensions', source], queryFn: () => listDimensions(source) });
}

export function useCreateDimension() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: DimensionCreate) => createDimension(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dimensions'] }),
  });
}

export function useUpdateDimension() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: DimensionUpdate }) => updateDimension(id, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['dimensions'] }),
  });
}

export function useDeleteDimension() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (id: string) => deleteDimension(id), onSuccess: () => qc.invalidateQueries({ queryKey: ['dimensions'] }) });
}
