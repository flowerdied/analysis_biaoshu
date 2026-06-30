import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { DimensionSpec } from '@/types';

const TYPE_COLORS: Record<string, string> = {
  '实质性': 'bg-red-100 text-red-700',
  '评分项': 'bg-yellow-100 text-yellow-700',
  '信息性': 'bg-blue-100 text-blue-700',
};

export default function DimensionCard({ dim, onEdit, onDelete }: {
  dim: DimensionSpec;
  onEdit?: (dim: DimensionSpec) => void;
  onDelete?: (id: string) => void;
}) {
  return (
    <div className={`border rounded-lg p-3 ${dim.source === 'user' ? 'border-blue-300 bg-blue-50/30' : 'border-gray-200'}`}>
      <div className="flex items-center justify-between mb-1">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-mono text-gray-400">{dim.id}</span>
          <span className="font-semibold text-sm">{dim.name}</span>
        </div>
        <Badge variant="outline" className={TYPE_COLORS[dim.requirement_type] || ''}>{dim.requirement_type}</Badge>
      </div>
      <p className="text-xs text-gray-500 mt-1">关键词: {dim.find_hints.slice(0, 4).join(', ')}{dim.find_hints.length > 4 ? '...' : ''}</p>
      {dim.locate_in.length > 0 && <p className="text-xs text-gray-400 mt-0.5">定位: {dim.locate_in.join(', ')}</p>}
      <div className="flex items-center gap-2 mt-2">
        <Badge variant="secondary" className="text-[10px]">{dim.source === 'seed' ? '种子' : '用户新增'}</Badge>
        {dim.source === 'user' && (
          <div className="flex gap-1 ml-auto">
            {onEdit && <Button variant="ghost" size="sm" className="h-6 text-xs px-2" onClick={() => onEdit(dim)}>✏️</Button>}
            {onDelete && <Button variant="ghost" size="sm" className="h-6 text-xs px-2 text-red-500" onClick={() => onDelete(dim.id)}>🗑</Button>}
          </div>
        )}
      </div>
    </div>
  );
}
