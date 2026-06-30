import { useState } from 'react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { useTasks, useDeleteTask } from '@/hooks/useTasks';
import TaskCard from './TaskCard';

export default function TaskList() {
  const [page, setPage] = useState(1);
  const [q, setQ] = useState('');
  const [search, setSearch] = useState('');
  const { data, isLoading } = useTasks(page, 20, search);
  const deleteTask = useDeleteTask();

  return (
    <div>
      <div className="flex items-center gap-2 mb-4">
        <Input placeholder="搜索标书名称..." value={q} onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && setSearch(q)} className="max-w-xs" />
        <Button variant="outline" size="sm" onClick={() => setSearch(q)}>搜索</Button>
      </div>
      {isLoading && <p className="text-sm text-gray-500 py-4">加载中...</p>}
      {data?.tasks.length === 0 && !isLoading && (
        <p className="text-sm text-gray-400 py-8 text-center">暂无分析记录，点击「新建分析」开始</p>
      )}
      <div className="space-y-3">
        {data?.tasks.map(task => (
          <TaskCard key={task.task_id} task={task} onDelete={(id) => deleteTask.mutate(id)} />
        ))}
      </div>
      {data && data.total > data.limit && (
        <div className="flex items-center justify-center gap-2 mt-4">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}>上一页</Button>
          <span className="text-sm text-gray-500">{page} / {Math.ceil(data.total / data.limit)}</span>
          <Button variant="outline" size="sm" disabled={page >= Math.ceil(data.total / data.limit)} onClick={() => setPage(p => p + 1)}>下一页</Button>
        </div>
      )}
    </div>
  );
}
