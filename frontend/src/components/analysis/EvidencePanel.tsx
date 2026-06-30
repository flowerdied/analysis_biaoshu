import { useState } from 'react';
import { Button } from '@/components/ui/button';
import type { Evidence } from '@/types';

export default function EvidencePanel({ evidence }: { evidence: Evidence[] }) {
  const [show, setShow] = useState(false);
  if (!evidence || evidence.length === 0) return null;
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
              <p className="text-gray-400 mt-1">
                {e.page > 0 ? `📄 p.${e.page}` : `📍 段落块 ${e.chunk_id || '(未知)'}`}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
