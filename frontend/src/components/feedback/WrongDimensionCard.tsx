import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import type { DimensionFinding } from '@/types';

export default function WrongDimensionCard({ dim, reason, onReasonChange, onUndo }: {
  dim: DimensionFinding; reason: string; onReasonChange: (reason: string) => void; onUndo: () => void;
}) {
  return (
    <Card className="border-red-300 bg-red-50/50">
      <CardContent className="p-4">
        <div className="flex items-start justify-between">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="font-semibold text-sm">{dim.dimension_id} {dim.dimension_name}</span>
              <span className="text-xs bg-red-100 text-red-700 px-1.5 py-0.5 rounded">❌ 已标记错误</span>
            </div>
            <p className="text-sm text-red-700 line-through mt-1">{dim.value || '(无具体值)'}</p>
            {dim.evidence && dim.evidence.length > 0 && <p className="text-xs text-gray-500 mt-0.5">📎 原证据：p.{dim.evidence[0].page}</p>}
            <div className="mt-3">
              <p className="text-xs text-gray-500 mb-1">错误原因：</p>
              <Input className="text-sm h-8" placeholder="说明哪里错了..." value={reason} onChange={(e) => onReasonChange(e.target.value)} />
            </div>
          </div>
          <Button variant="ghost" size="sm" className="text-xs flex-shrink-0 ml-3" onClick={onUndo}>↩️ 撤销</Button>
        </div>
      </CardContent>
    </Card>
  );
}
