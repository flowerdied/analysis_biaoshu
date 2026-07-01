import { useState } from 'react';
import { Button } from '@/components/ui/button';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription,
} from '@/components/ui/dialog';
import type { Evidence } from '@/types';

export default function EvidencePanel({ evidence, taskId }: { evidence: Evidence[]; taskId?: string }) {
  const [show, setShow] = useState(false);
  const [chunkPopover, setChunkPopover] = useState<string | null>(null);
  const [screenshotPage, setScreenshotPage] = useState<number | null>(null);
  if (!evidence || evidence.length === 0) return null;

  const showChunkContext = (chunkId: string, quote: string) => {
    if (chunkPopover === chunkId) {
      setChunkPopover(null);
    } else {
      setChunkPopover(chunkId);
    }
  };

  const handlePageClick = (e: React.MouseEvent, page: number) => {
    e.preventDefault();
    setScreenshotPage(page);
  };

  return (
    <div>
      <Button variant="link" size="sm" className="text-xs text-blue-600 p-0 h-auto" onClick={() => setShow(!show)}>
        📎 查看证据 ({evidence.length} 条)
      </Button>
      {show && (
        <div className="mt-2 space-y-2">
          {evidence.map((e, i) => (
            <div key={i} className="bg-gray-50 rounded p-2 text-xs">
              <p className="text-gray-700 italic">"{e.verbatim_quote}"</p>
              <p className="text-gray-400 mt-1 flex items-center gap-1.5 flex-wrap">
                {e.page > 0 ? (
                  <span
                    onClick={(ev) => handlePageClick(ev, e.page)}
                    className="text-blue-600 hover:underline cursor-pointer"
                  >
                    📄 第 {e.page} 页
                  </span>
                ) : (
                  <span
                    onClick={() => showChunkContext(e.chunk_id, e.verbatim_quote)}
                    className="text-gray-600 cursor-pointer hover:underline"
                  >
                    📍 段落块 {e.chunk_id || '(未知)'}
                  </span>
                )}
                {e.section_path && <span className="text-gray-300">·</span>}
                {e.section_path && <span>📂 {e.section_path}</span>}
              </p>
              {chunkPopover === e.chunk_id && (
                <div className="mt-1.5 p-2 bg-white border border-gray-200 rounded text-xs text-gray-600 whitespace-pre-wrap max-h-32 overflow-auto">
                  {e.verbatim_quote}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Screenshot dialog */}
      <Dialog open={screenshotPage !== null} onOpenChange={(open) => { if (!open) setScreenshotPage(null); }}>
        <DialogContent className="sm:max-w-2xl max-h-[90vh] overflow-auto">
          <DialogHeader>
            <DialogTitle>📄 第 {screenshotPage} 页截图</DialogTitle>
            <DialogDescription>任务 {taskId} — 来源页面 {screenshotPage}</DialogDescription>
          </DialogHeader>
          {screenshotPage && taskId && (
            <img
              src={`/api/files/${taskId}/screenshot?page=${screenshotPage}`}
              alt={`第 ${screenshotPage} 页截图`}
              className="w-full border rounded"
              style={{ maxHeight: '70vh', objectFit: 'contain' }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
