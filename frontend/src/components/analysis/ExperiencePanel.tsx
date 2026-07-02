import { useState, useEffect, useCallback } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent } from '@/components/ui/card';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { listExperience, createExperience, updateExperience, deleteExperience } from '@/api/client';
import type { ExperienceItem, ExperienceCreate } from '@/types';

const CATEGORIES = ['资质', '商务', '技术', '法律', '风险'];

const CATEGORY_COLORS: Record<string, string> = {
  '资质': 'bg-purple-100 text-purple-700',
  '商务': 'bg-blue-100 text-blue-700',
  '技术': 'bg-green-100 text-green-700',
  '法律': 'bg-orange-100 text-orange-700',
  '风险': 'bg-red-100 text-red-700',
};

interface ExperienceFormData {
  standard: string;
  source: string;
  category: string;
  tagsInput: string;
}

const emptyForm = (): ExperienceFormData => ({
  standard: '',
  source: '',
  category: '商务',
  tagsInput: '',
});

function fillForm(item: ExperienceItem): ExperienceFormData {
  return {
    standard: item.standard,
    source: item.source || '',
    category: item.category || '商务',
    tagsInput: (item.tags || []).join(', '),
  };
}

interface ExperiencePanelProps {
  /** Optional context from the current analysis for filtering suggestions. */
  contextDimensions?: { dimension_name: string; category: string }[];
  contextCategory?: string;
}

export default function ExperiencePanel({ contextDimensions, contextCategory }: ExperiencePanelProps) {
  const [items, setItems] = useState<ExperienceItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState(contextCategory && contextCategory !== '全部' ? contextCategory : '全部');

  // dialog state
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<ExperienceItem | null>(null);
  const [form, setForm] = useState<ExperienceFormData>(emptyForm());
  const [saving, setSaving] = useState(false);

  const fetchItems = useCallback(async () => {
    setIsLoading(true);
    try {
      const params: { category?: string; search?: string } = {};
      if (categoryFilter !== '全部') params.category = categoryFilter;
      if (search.trim()) params.search = search.trim();
      const data = await listExperience(params);
      setItems(data);
    } catch {
      setItems([]);
    } finally {
      setIsLoading(false);
    }
  }, [categoryFilter, search]);

  useEffect(() => {
    fetchItems();
  }, [fetchItems]);

  const openCreate = () => {
    setEditingItem(null);
    setForm(emptyForm());
    setDialogOpen(true);
  };

  const openEdit = (item: ExperienceItem) => {
    setEditingItem(item);
    setForm(fillForm(item));
    setDialogOpen(true);
  };

  const handleSave = async () => {
    if (!form.standard.trim()) return;
    const payload: ExperienceCreate = {
      standard: form.standard.trim(),
      source: form.source.trim() || undefined,
      category: form.category || undefined,
      tags: form.tagsInput
        .split(/[,，]/)
        .map(s => s.trim())
        .filter(Boolean),
    };
    setSaving(true);
    try {
      if (editingItem) {
        await updateExperience(editingItem.id, payload);
      } else {
        await createExperience(payload);
      }
      setDialogOpen(false);
      setEditingItem(null);
      fetchItems();
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string, standard: string) => {
    if (!confirm(`确定删除经验「${standard.slice(0, 40)}」?`)) return;
    try {
      await deleteExperience(id);
      fetchItems();
    } catch {
      // ignored
    }
  };

  return (
    <div className="bg-white rounded-lg border p-4">
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-lg font-semibold">📋 审核标准库</h2>
        <Button
          size="sm"
          variant="outline"
          className="border-amber-300 text-amber-600 hover:bg-amber-50"
          onClick={openCreate}
        >
          + 新增标准
        </Button>
      </div>

      {/* Search & Filter */}
      <div className="flex gap-2 mb-3">
        <Input
          placeholder="搜索经验（关键词）..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="h-8 text-sm flex-1"
        />
        <Select value={categoryFilter} onValueChange={(v) => v && setCategoryFilter(v)}>
          <SelectTrigger className="h-8 text-sm w-28">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="全部">全部</SelectItem>
            {CATEGORIES.map((c) => (
              <SelectItem key={c} value={c}>{c}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Context hint: relevant dimensions from current analysis */}
      {contextDimensions && contextDimensions.length > 0 && (
        <div className="mb-3 flex flex-wrap gap-1 items-center">
          <span className="text-[10px] text-gray-400 mr-1">相关维度:</span>
          {contextDimensions.slice(0, 6).map((d, i) => (
            <button
              key={i}
              className="text-[10px] bg-amber-50 text-amber-700 px-1.5 py-0.5 rounded hover:bg-amber-100 cursor-pointer border border-amber-200"
              title={`搜索: ${d.dimension_name}`}
              onClick={() => { setSearch(d.dimension_name); if (d.category) setCategoryFilter(d.category); }}
            >
              {d.dimension_name}
            </button>
          ))}
          {contextDimensions.length > 6 && (
            <span className="text-[10px] text-gray-400">+{contextDimensions.length - 6} 更多</span>
          )}
        </div>
      )}

      {/* List */}
      {isLoading && <p className="text-sm text-gray-400 py-4 text-center">加载中...</p>}

      {!isLoading && items.length === 0 && (
        <p className="text-sm text-gray-400 py-8 text-center">
          暂无审核标准，点击「新增标准」开始添加
        </p>
      )}

      <div className="space-y-2 max-h-[600px] overflow-y-auto">
        {items.map((item) => (
          <Card key={item.id} className="border-gray-200">
            <CardContent className="p-3">
              <div className="flex items-start justify-between gap-2">
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-gray-800 leading-relaxed line-clamp-3" title={item.standard}>
                    {item.standard}
                  </p>
                </div>
                <div className="flex gap-1 shrink-0">
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-6 text-xs px-2"
                    onClick={() => openEdit(item)}
                  >
                    ✏️
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-6 text-xs px-2 text-red-500"
                    onClick={() => handleDelete(item.id, item.standard)}
                  >
                    🗑
                  </Button>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 mt-2">
                {item.source && (
                  <Badge variant="secondary" className="text-[10px]">
                    📄 {item.source}
                  </Badge>
                )}
                {item.category && (
                  <Badge
                    variant="outline"
                    className={`text-[10px] ${CATEGORY_COLORS[item.category] || 'bg-gray-100 text-gray-600'}`}
                  >
                    {item.category}
                  </Badge>
                )}
                {(item.tags || []).slice(0, 4).map((tag) => (
                  <Badge key={tag} variant="outline" className="text-[10px] bg-gray-50 text-gray-500">
                    {tag}
                  </Badge>
                ))}
                {(item.tags || []).length > 4 && (
                  <span className="text-[10px] text-gray-400">+{item.tags.length - 4}</span>
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Create / Edit Dialog */}
      <Dialog open={dialogOpen} onOpenChange={(open) => { setDialogOpen(open); if (!open) setEditingItem(null); }}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{editingItem ? '编辑经验' : '新增经验'}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <label className="text-sm font-medium">经验知识 *（格式：当……，应……）</label>
              <Textarea
                value={form.standard}
                onChange={(e) => setForm((f) => ({ ...f, standard: e.target.value }))}
                placeholder="例如：当评标办法要求提供类似项目业绩时，应在技术标中附上近3年同类项目合同扫描件及验收报告。"
                rows={3}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-sm font-medium">来源</label>
                <Input
                  value={form.source}
                  onChange={(e) => setForm((f) => ({ ...f, source: e.target.value }))}
                  placeholder="例如：2024年市政项目"
                />
              </div>
              <div>
                <label className="text-sm font-medium">类别</label>
                <Select
                  value={form.category}
                  onValueChange={(v) => v && setForm((f) => ({ ...f, category: v }))}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {CATEGORIES.map((c) => (
                      <SelectItem key={c} value={c}>{c}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div>
              <label className="text-sm font-medium">标签（逗号分隔）</label>
              <Input
                value={form.tagsInput}
                onChange={(e) => setForm((f) => ({ ...f, tagsInput: e.target.value }))}
                placeholder="业绩, 合同, 验收"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-2">
            <Button variant="outline" onClick={() => setDialogOpen(false)}>
              取消
            </Button>
            <Button
              onClick={handleSave}
              disabled={saving || !form.standard.trim()}
            >
              {editingItem ? '保存修改' : '保存经验'}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
