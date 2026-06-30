import { useNavigate } from 'react-router-dom';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { TaskInfo } from '@/types';

const STATUS_MAP: Record<string, { label: string; variant: 'default' | 'secondary' | 'destructive' | 'outline' }> = {
  queued: { label: '排队中', variant: 'secondary' },
  running: { label: '分析中', variant: 'default' },
  completed: { label: '已完成', variant: 'outline' },
  failed: { label: '失败', variant: 'destructive' },
};

export default function TaskCard({ task, onDelete }: { task: TaskInfo; onDelete?: (id: string) => void }) {
  const navigate = useNavigate();
  const st = STATUS_MAP[task.status] || STATUS_MAP.queued;

  return (
    <Card className="cursor-pointer hover:shadow-md transition-shadow" onClick={() => navigate(`/analysis/${task.task_id}`)}>
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <h3 className="font-semibold text-sm truncate">{task.doc_names.join(', ')}</h3>
              <Badge variant={st.variant as any}>{st.label}</Badge>
            </div>
            <div className="flex gap-4 text-xs text-gray-500">
              <span>📅 {new Date(task.created_at).toLocaleString('zh-CN')}</span>
              {task.page_count > 0 && <span>📄 {task.page_count} 页</span>}
              {task.status === 'completed' && (
                <span className="text-green-600">✅ {task.dimension_hit}/{task.dimension_total} 维度命中</span>
              )}
            </div>
            {task.error && <p className="text-xs text-red-500 mt-1 truncate">{task.error}</p>}
          </div>
          {onDelete && (
            <Button variant="ghost" size="sm" className="text-gray-400 hover:text-red-600 flex-shrink-0"
              onClick={(e) => { e.stopPropagation(); onDelete(task.task_id); }}>
              🗑
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
