import { useState, useMemo } from 'react';
import { Button } from '@/components/ui/button';

export default function ExperiencePanel({ experiences }: { experiences: string[] }) {
  const [expanded, setExpanded] = useState(false);

  // 去重（以防后端传了重复）
  const unique = useMemo(() => [...new Set(experiences.filter(e => e.trim()))], [experiences]);

  if (!unique || unique.length === 0) return null;

  return (
    <div className="mt-4 p-3 bg-amber-50 border border-amber-200 rounded-lg">
      <div className="flex items-center justify-between">
        <p className="text-sm text-amber-800 font-medium">
          📝 本次参考了 {unique.length} 条历史经验
        </p>
        <Button
          variant="link" size="sm" className="text-xs text-amber-700 p-0 h-auto"
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? '收起全部' : '展开全部'}
        </Button>
      </div>
      {expanded && (
        <div className="mt-2 space-y-1.5 max-h-64 overflow-y-auto">
          {unique.map((exp, i) => (
            <div key={i} className="bg-white rounded px-2.5 py-1.5 text-xs text-gray-600 border border-amber-100">
              <span className="text-amber-500 mr-1.5">{i + 1}.</span>
              {exp}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
