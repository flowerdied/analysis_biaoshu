import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import EvidencePanel from './EvidencePanel';
import type { HiddenRequirement } from '@/types';

const RISK_COLORS: Record<string, string> = {
  '废标风险': 'bg-red-100 text-red-700',
  '失分风险': 'bg-yellow-100 text-yellow-700',
  '正常': 'bg-green-100 text-green-700',
};

export default function HiddenRequirementCard({ item, taskId }: { item: HiddenRequirement; taskId?: string }) {
  return (
    <Card className="border-yellow-400 bg-yellow-50/60">
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          <span className="text-lg flex-shrink-0">⚖️</span>
          <div className="flex-1 min-w-0 space-y-2">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-semibold text-sm text-yellow-800">
                {item.dimension_id} {item.dimension_name}
              </span>
              <Badge variant="outline" className="text-[10px]">{item.requirement_type}</Badge>
              {item.risk_flag !== '正常' && (
                <Badge className={RISK_COLORS[item.risk_flag] || ''}>{item.risk_flag}</Badge>
              )}
              <span className="text-[10px] text-gray-400">
                置信度 {(item.confidence * 100).toFixed(0)}%
              </span>
            </div>
            <p className="text-sm text-gray-700">{item.value}</p>
            {item.suggestion && (
              <div className="text-xs text-blue-700 bg-blue-50 border border-blue-200 rounded p-2 flex items-start gap-1.5">
                <span className="flex-shrink-0">💡</span>
                <span>{item.suggestion}</span>
              </div>
            )}
            {item.evidence && item.evidence.length > 0 && (
              <div className="text-xs text-gray-500">
                <p className="mb-1">
                  📎 依据 {item.evidence.length > 1 ? `（${item.evidence.length} 处）` : ''}
                </p>
                <EvidencePanel evidence={item.evidence || []} taskId={taskId} />
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
