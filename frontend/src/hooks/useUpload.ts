import { useMutation } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { createAnalysis } from '@/api/client';

export function useUpload() {
  const navigate = useNavigate();
  return useMutation({
    mutationFn: (files: File[]) => createAnalysis(files),
    onSuccess: (data) => { navigate(`/analysis/${data.task_id}`); },
  });
}
