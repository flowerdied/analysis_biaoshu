import { useState, useRef } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { useUpload } from '@/hooks/useUpload';

export default function UploadDialog() {
  const [open, setOpen] = useState(false);
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const upload = useUpload();

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault(); setDragging(false);
    setFiles(prev => [...prev, ...Array.from(e.dataTransfer.files)]);
  };

  const handleSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) setFiles(prev => [...prev, ...Array.from(e.target.files!)]);
  };

  const handleSubmit = () => {
    if (files.length === 0) return;
    upload.mutate(files);
    setOpen(false); setFiles([]);
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button className="bg-blue-600 hover:bg-blue-700" />}>
        + 新建分析
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader><DialogTitle>上传标书文件</DialogTitle></DialogHeader>
        <div className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors cursor-pointer ${dragging ? 'border-blue-400 bg-blue-50' : 'border-gray-300'}`}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={handleDrop}
          onClick={() => inputRef.current?.click()}>
          <p className="text-sm text-gray-500 mb-2">拖拽文件到此处，或点击选择</p>
          <p className="text-xs text-gray-400">支持 PDF / DOC / DOCX / XLS / XLSX</p>
          <input ref={inputRef} type="file" multiple accept=".pdf,.doc,.docx,.xls,.xlsx" className="hidden" onChange={handleSelect} />
        </div>
        {files.length > 0 && (
          <div className="space-y-1 max-h-32 overflow-auto">
            {files.map((f, i) => (
              <div key={i} className="flex items-center justify-between text-sm bg-gray-50 rounded px-3 py-1.5">
                <span className="truncate">{f.name}</span>
                <button onClick={() => setFiles(prev => prev.filter((_, idx) => idx !== i))} className="text-red-400 hover:text-red-600 ml-2">×</button>
              </div>
            ))}
          </div>
        )}
        <div className="flex justify-end gap-2 mt-2">
          <Button variant="outline" onClick={() => { setOpen(false); setFiles([]); }}>取消</Button>
          <Button onClick={handleSubmit} disabled={files.length === 0 || upload.isPending}>
            {upload.isPending ? '提交中...' : `开始分析 (${files.length} 个文件)`}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
