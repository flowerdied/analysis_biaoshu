import { useState, useEffect } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import type { DimensionSpec, DimensionCreate } from '@/types';

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSave: (data: DimensionCreate) => void;
  editDim?: DimensionSpec | null;
  isPending?: boolean;
}

export default function DimensionDialog({ open, onOpenChange, onSave, editDim, isPending }: Props) {
  const [name, setName] = useState('');
  const [category, setCategory] = useState('商务');
  const [reqType, setReqType] = useState<'实质性' | '评分项' | '信息性'>('信息性');
  const [hints, setHints] = useState('');
  const [locateIn, setLocateIn] = useState('');
  const [description, setDescription] = useState('');

  useEffect(() => {
    if (editDim) {
      setName(editDim.name); setCategory(editDim.category); setReqType(editDim.requirement_type);
      setHints(editDim.find_hints.join(', ')); setLocateIn(editDim.locate_in.join(', '));
      setDescription(editDim.description || '');
    } else {
      setName(''); setCategory('商务'); setReqType('信息性'); setHints(''); setLocateIn(''); setDescription('');
    }
  }, [editDim, open]);

  const handleSubmit = () => {
    if (!name.trim() || !hints.trim()) return;
    onSave({ name: name.trim(), category, requirement_type: reqType, find_hints: hints.split(',').map(s => s.trim()).filter(Boolean), locate_in: locateIn.split(',').map(s => s.trim()).filter(Boolean), description });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader><DialogTitle>{editDim ? `编辑维度 ${editDim.id}` : '新增维度规则'}</DialogTitle></DialogHeader>
        <div className="space-y-3">
          <div><label className="text-sm font-medium">维度名称 *</label><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="例如：绿色施工要求" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="text-sm font-medium">类别 *</label>
              <Select value={category} onValueChange={(v) => v && setCategory(v)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>{['资格','商务','技术','法律','价格'].map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div><label className="text-sm font-medium">要求类型 *</label>
              <Select value={reqType} onValueChange={(v) => setReqType(v as typeof reqType)}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="实质性">实质性</SelectItem><SelectItem value="评分项">评分项</SelectItem><SelectItem value="信息性">信息性</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
          <div><label className="text-sm font-medium">触发关键词 *（逗号分隔）</label><Input value={hints} onChange={(e) => setHints(e.target.value)} placeholder="环保, 绿色建筑, 节能减排" /></div>
          <div><label className="text-sm font-medium">文档中位置提示</label><Input value={locateIn} onChange={(e) => setLocateIn(e.target.value)} placeholder="技术规范, 合同条款" /></div>
          <div><label className="text-sm font-medium">详细说明</label><Textarea value={description} onChange={(e) => setDescription(e.target.value)} rows={2} /></div>
        </div>
        <div className="flex justify-end gap-2 mt-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>取消</Button>
          <Button onClick={handleSubmit} disabled={isPending || !name.trim() || !hints.trim()}>{editDim ? '保存修改' : '保存维度'}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
