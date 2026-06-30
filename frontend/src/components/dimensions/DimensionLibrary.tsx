import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { useDimensions, useCreateDimension, useDeleteDimension, useUpdateDimension } from '@/hooks/useDimensions';
import DimensionCard from './DimensionCard';
import DimensionDialog from './DimensionDialog';
import type { DimensionSpec, DimensionCreate } from '@/types';

export default function DimensionLibrary() {
  const { data: dims, isLoading } = useDimensions();
  const createDim = useCreateDimension();
  const deleteDim = useDeleteDimension();
  const updateDim = useUpdateDimension();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editDim, setEditDim] = useState<DimensionSpec | null>(null);

  const handleSave = (data: DimensionCreate) => {
    if (editDim) {
      updateDim.mutate({ id: editDim.id, body: data }, { onSuccess: () => { setDialogOpen(false); setEditDim(null); } });
    } else {
      createDim.mutate(data, { onSuccess: () => { setDialogOpen(false); } });
    }
  };

  return (
    <div className="bg-white rounded-lg border p-4">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold">🗂️ 维度规则库</h2>
        <Button size="sm" variant="outline" className="border-blue-300 text-blue-600 hover:bg-blue-50" onClick={() => { setEditDim(null); setDialogOpen(true); }}>
          + 新增维度
        </Button>
      </div>
      {isLoading && <p className="text-sm text-gray-400">加载中...</p>}
      <div className="space-y-2 max-h-[600px] overflow-y-auto">
        {dims?.map(dim => (
          <DimensionCard key={dim.id} dim={dim}
            onEdit={dim.source === 'user' ? (d) => { setEditDim(d); setDialogOpen(true); } : undefined}
            onDelete={dim.source === 'user' ? (id) => { if (confirm('确定删除该维度?')) deleteDim.mutate(id); } : undefined}
          />
        ))}
      </div>
      <DimensionDialog open={dialogOpen} onOpenChange={(open) => { setDialogOpen(open); if (!open) setEditDim(null); }}
        onSave={handleSave} editDim={editDim} isPending={createDim.isPending || updateDim.isPending} />
    </div>
  );
}
