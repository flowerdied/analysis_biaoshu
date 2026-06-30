import { useState, useEffect, useRef, useCallback } from 'react';
import type { SSEProgressEvent } from '@/types';

interface SSEState {
  stage: string;
  message: string;
  percent: number;
  dimension?: string;
  isComplete: boolean;
  error: string | null;
}

export function useSSE(taskId: string | null, ssePath?: string) {
  const [state, setState] = useState<SSEState>({
    stage: '', message: '准备中...', percent: 0, isComplete: false, error: null,
  });
  const eventSourceRef = useRef<EventSource | null>(null);

  const connect = useCallback(() => {
    if (!taskId) return;
    const endpoint = ssePath ?? `/api/analysis/${taskId}/sse`;
    const es = new EventSource(endpoint);
    eventSourceRef.current = es;

    es.addEventListener('progress', (e) => {
      const data: SSEProgressEvent = JSON.parse(e.data);
      setState({ stage: data.stage, message: data.message, percent: data.percent, dimension: data.dimension, isComplete: false, error: null });
    });
    es.addEventListener('complete', () => {
      setState(s => ({ ...s, isComplete: true, stage: 'complete', message: '分析完成', percent: 100 }));
      es.close();
    });
    es.addEventListener('error', (e) => {
      let msg = '连接中断';
      try { const data = JSON.parse((e as MessageEvent).data); msg = data.message || msg; } catch {}
      setState(s => ({ ...s, error: msg }));
      es.close();
    });
  }, [taskId, ssePath]);

  useEffect(() => { connect(); return () => { eventSourceRef.current?.close(); }; }, [connect]);

  return state;
}
