import { Progress } from '@/components/ui/progress';

const STAGE_LABELS: Record<string, string> = {
  parsing: '📄 解析文档',
  extracting: '🔍 提取维度',
  reducing: '🔗 合并结果',
  auditing: '✅ 审计证据',
  inferring: '🧠 推断隐藏要求',
  experience: '📝 总结分析经验',
  complete: '🎉 分析完成',
};

export default function ProgressPanel({ stage, message, percent, error }: {
  stage: string; message: string; percent: number; error: string | null;
}) {
  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
        <p className="text-red-600 font-medium">分析失败</p>
        <p className="text-sm text-red-500 mt-1">{error}</p>
      </div>
    );
  }
  return (
    <div className="bg-white border rounded-lg p-6">
      <div className="flex items-center gap-3 mb-4">
        <span className="text-2xl">{stage === 'complete' ? '🎉' : '⏳'}</span>
        <div>
          <p className="font-semibold text-gray-800">{STAGE_LABELS[stage] || '处理中...'}</p>
          <p className="text-sm text-gray-500">{message}</p>
        </div>
      </div>
      <Progress value={percent} className="h-2" />
      <p className="text-xs text-gray-400 mt-2 text-right">{Math.round(percent)}%</p>
    </div>
  );
}
