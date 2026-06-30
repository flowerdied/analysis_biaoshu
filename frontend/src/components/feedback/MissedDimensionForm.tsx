import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

interface MissedDimData {
  name: string; category: string; requirement_type: '实质性' | '评分项' | '信息性';
  find_hints: string[]; locate_in: string[];
}

export default function MissedDimensionForm({ data, onChange, onRemove, index }: {
  data: MissedDimData; onChange: (d: MissedDimData) => void; onRemove: () => void; index: number;
}) {
  return (
    <div className="border-2 border-dashed border-yellow-300 rounded-lg p-4 bg-yellow-50/30">
      <div className="flex items-start gap-3">
        <span className="text-lg mt-1">⚠️</span>
        <div className="flex-1 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-yellow-800">遗漏维度 #{index + 1}</span>
            <Button variant="ghost" size="sm" className="text-xs text-red-500 h-7" onClick={onRemove}>✕ 移除</Button>
          </div>
          <div><label className="text-xs text-gray-500 mb-1 block">维度名称 *</label>
            <Input className="h-8 text-sm" placeholder="例如：联合体投标要求" value={data.name}
              onChange={(e) => onChange({ ...data, name: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="text-xs text-gray-500 mb-1 block">类别</label>
              <Select value={data.category} onValueChange={(v) => onChange({ ...data, category: v ?? '' })}>
                <SelectTrigger className="h-8 text-sm"><SelectValue /></SelectTrigger>
                <SelectContent>{['资格','商务','技术','法律','价格'].map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
              </Select></div>
            <div><label className="text-xs text-gray-500 mb-1 block">要求类型</label>
              <Select value={data.requirement_type} onValueChange={(v) => { if (v) onChange({ ...data, requirement_type: v as '实质性' | '评分项' | '信息性' }); }}>
                <SelectTrigger className="h-8 text-sm"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="实质性">实质性</SelectItem><SelectItem value="评分项">评分项</SelectItem><SelectItem value="信息性">信息性</SelectItem></SelectContent>
              </Select></div>
          </div>
          <div><label className="text-xs text-gray-500 mb-1 block">触发关键词</label>
            <Input className="h-8 text-sm" placeholder="联合体, 牵头方" value={data.find_hints.join(', ')}
              onChange={(e) => onChange({ ...data, find_hints: e.target.value.split(',').map(s => s.trim()).filter(Boolean) })} /></div>
          <div><label className="text-xs text-gray-500 mb-1 block">文档中位置（可选）</label>
            <Input className="h-8 text-sm" placeholder="p.30-32 · 投标人须知" value={data.locate_in.join(', ')}
              onChange={(e) => onChange({ ...data, locate_in: e.target.value.split(',').map(s => s.trim()).filter(Boolean) })} /></div>
        </div>
      </div>
    </div>
  );
}
