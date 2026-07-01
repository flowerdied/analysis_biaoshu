import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import EvidencePanel from './EvidencePanel';
import type { DimensionFinding } from '@/types';

const RISK_COLORS: Record<string, string> = {
  '废标风险': 'bg-red-100 text-red-700',
  '失分风险': 'bg-yellow-100 text-yellow-700',
  '正常': 'bg-green-100 text-green-700',
};

export default function HitDimensionCard({ dim, onMarkWrong, taskId }: {
  dim: DimensionFinding;
  onMarkWrong?: (dim: DimensionFinding) => void;
  taskId?: string;
}) {
  return (
    <Card className="border-green-200 bg-green-50/30">
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span className="font-semibold text-sm">{dim.dimension_id} {dim.dimension_name}</span>
              <Badge variant="outline" className="text-[10px]">{dim.requirement_type}</Badge>
              {dim.risk_flag !== '正常' && <Badge className={RISK_COLORS[dim.risk_flag] || ''}>{dim.risk_flag}</Badge>}
              <span className="text-[10px] text-gray-400">置信度 {(dim.confidence * 100).toFixed(0)}%</span>
            </div>
            <p className="text-sm text-gray-800 font-medium mt-1">{dim.value || '(无具体值)'}</p>
            {dim.evidence && dim.evidence.length > 0 && (
              <p className="text-xs text-gray-500 mt-0.5">
                {dim.evidence[0].page > 0 && taskId ? (
                  <a
                    href={`/api/files/${taskId}/source#page=${dim.evidence[0].page}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-blue-600 hover:underline cursor-pointer"
                  >
                    📄 第 {dim.evidence[0].page} 页
                  </a>
                ) : (
                  <span>📄 p.{dim.evidence[0].page}</span>
                )}
                {dim.evidence[0].section_path ? ` · 📂 ${dim.evidence[0].section_path}` : ''}
                {dim.evidence.length > 1 ? ` 等 ${dim.evidence.length} 处` : ''}
              </p>
            )}
            <EvidencePanel evidence={dim.evidence || []} taskId={taskId} />
          </div>
          {onMarkWrong && (
            <Button variant="outline" size="sm" className="text-xs border-red-300 text-red-600 hover:bg-red-50 flex-shrink-0 ml-3"
              onClick={() => onMarkWrong(dim)}>❌ 标记为错误</Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
