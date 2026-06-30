import { useState, useRef, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useSSE } from '@/hooks/useSSE';
import { createSelfAudit, getSelfAudit } from '@/api/client';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import ProgressPanel from '@/components/analysis/ProgressPanel';
import type { AuditMatch, SelfAuditTaskInfo } from '@/types';

/* ---------- helpers ---------- */

const LEVEL_VARIANT: Record<string, 'default' | 'secondary' | 'destructive' | 'outline' | 'ghost'> = {
  '满足': 'default',
  '部分满足': 'secondary',
  '不满足': 'destructive',
  '不确定': 'outline',
};

const LEVEL_ICON: Record<string, string> = {
  '满足': '✅',   // ✅
  '部分满足': '⚠️', // ⚠️
  '不满足': '❌', // ❌
  '不确定': '❓', // ❓
};

const RISK_VARIANT: Record<string, 'default' | 'secondary' | 'destructive' | 'outline' | 'ghost'> = {
  '废标风险': 'destructive',
  '失分风险': 'secondary',
  '正常': 'outline',
};

/* ---------- upload form (no taskId) ---------- */

function UploadForm() {
  const navigate = useNavigate();
  const [tenderFiles, setTenderFiles] = useState<File[]>([]);
  const [enterpriseFiles, setEnterpriseFiles] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const tenderInputRef = useRef<HTMLInputElement>(null);
  const enterpriseInputRef = useRef<HTMLInputElement>(null);

  const [tenderDragging, setTenderDragging] = useState(false);
  const [enterpriseDragging, setEnterpriseDragging] = useState(false);

  const handleSubmit = async () => {
    if (tenderFiles.length === 0 && enterpriseFiles.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const allFiles = [...tenderFiles, ...enterpriseFiles];
      const data = await createSelfAudit(allFiles);
      navigate(`/self-audit/${data.task_id}`);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '上传失败';
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleTenderDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setTenderDragging(false);
    const dropped = Array.from(e.dataTransfer.files);
    if (dropped.length > 0) setTenderFiles([dropped[0]]);
  };

  const handleEnterpriseDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setEnterpriseDragging(false);
    setEnterpriseFiles(prev => [...prev, ...Array.from(e.dataTransfer.files)]);
  };

  const dropZoneClasses = (dragging: boolean) =>
    `border-2 border-dashed rounded-lg p-6 text-center transition-colors cursor-pointer ${
      dragging ? 'border-blue-400 bg-blue-50' : 'border-gray-300 hover:border-gray-400'
    }`;

  return (
    <div className="max-w-xl mx-auto mt-8">
      <h1 className="text-xl font-bold mb-1">自资质审验</h1>
      <p className="text-sm text-gray-500 mb-6">上传标书与企业资质文件，系统将自动对照审查</p>

      {/* Tender file */}
      <label className="block text-sm font-medium text-gray-700 mb-1.5">标书文件</label>
      <div
        className={dropZoneClasses(tenderDragging)}
        onDragOver={(e) => { e.preventDefault(); setTenderDragging(true); }}
        onDragLeave={() => setTenderDragging(false)}
        onDrop={handleTenderDrop}
        onClick={() => tenderInputRef.current?.click()}
      >
        {tenderFiles.length === 0 ? (
          <>
            <p className="text-sm text-gray-500 mb-1">拖拽标书文件到此处，或点击选择</p>
            <p className="text-xs text-gray-400">支持 PDF / DOC / DOCX</p>
          </>
        ) : (
          <div className="flex items-center justify-between bg-gray-50 rounded px-3 py-1.5 text-sm">
            <span className="truncate">{tenderFiles[0].name}</span>
            <button
              onClick={(e) => { e.stopPropagation(); setTenderFiles([]); }}
              className="text-red-400 hover:text-red-600 ml-2"
            >
              ×
            </button>
          </div>
        )}
        <input
          ref={tenderInputRef}
          type="file"
          accept=".pdf,.doc,.docx"
          className="hidden"
          onChange={(e) => {
            if (e.target.files && e.target.files.length > 0) setTenderFiles([e.target.files[0]]);
          }}
        />
      </div>

      {/* Enterprise files */}
      <label className="block text-sm font-medium text-gray-700 mb-1.5 mt-4">企业资质文件</label>
      <div
        className={dropZoneClasses(enterpriseDragging)}
        onDragOver={(e) => { e.preventDefault(); setEnterpriseDragging(true); }}
        onDragLeave={() => setEnterpriseDragging(false)}
        onDrop={handleEnterpriseDrop}
        onClick={() => enterpriseInputRef.current?.click()}
      >
        <p className="text-sm text-gray-500 mb-1">拖拽企业资质文件到此处，或点击选择</p>
        <p className="text-xs text-gray-400">支持 PDF / DOC / DOCX / XLS / XLSX（可多选）</p>
        <input
          ref={enterpriseInputRef}
          type="file"
          multiple
          accept=".pdf,.doc,.docx,.xls,.xlsx"
          className="hidden"
          onChange={(e) => {
            if (e.target.files) setEnterpriseFiles(prev => [...prev, ...Array.from(e.target.files!)]);
          }}
        />
      </div>

      {/* File list */}
      {enterpriseFiles.length > 0 && (
        <div className="mt-3 space-y-1 max-h-36 overflow-auto">
          {enterpriseFiles.map((f, i) => (
            <div key={i} className="flex items-center justify-between text-sm bg-gray-50 rounded px-3 py-1.5">
              <span className="truncate">{f.name}</span>
              <button
                onClick={() => setEnterpriseFiles(prev => prev.filter((_, idx) => idx !== i))}
                className="text-red-400 hover:text-red-600 ml-2"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}

      {error && (
        <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded text-sm text-red-600">
          {error}
        </div>
      )}

      <div className="mt-6 flex justify-end">
        <Button
          className="bg-blue-600 hover:bg-blue-700"
          onClick={handleSubmit}
          disabled={submitting || (tenderFiles.length === 0 && enterpriseFiles.length === 0)}
        >
          {submitting ? '提交中...' : '开始审查'}
        </Button>
      </div>
    </div>
  );
}

/* ---------- match row ---------- */

function MatchRow({ match }: { match: AuditMatch }) {
  return (
    <div className="flex items-start gap-3 py-3 px-1 border-b border-gray-100 last:border-b-0">
      <span className="text-lg mt-0.5 shrink-0">{LEVEL_ICON[match.level] ?? '❓'}</span>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2 flex-wrap mb-0.5">
          <span className="text-xs font-mono text-gray-400">{match.requirement_id}</span>
          <Badge variant={LEVEL_VARIANT[match.level] ?? 'outline'}>{match.level}</Badge>
          <Badge variant={RISK_VARIANT[match.risk_flag] ?? 'outline'}>{match.risk_flag}</Badge>
          <Badge variant="ghost" className="text-gray-500">{match.requirement_type}</Badge>
        </div>
        <p className="text-sm text-gray-800">{match.requirement_text}</p>
        {match.gap && (
          <p className="text-xs text-gray-500 mt-1">
            <span className="font-medium">差距说明：</span>{match.gap}
          </p>
        )}
      </div>
    </div>
  );
}

/* ---------- results view (has taskId) ---------- */

function ResultsView({ taskId }: { taskId: string }) {
  const sse = useSSE(taskId, `/api/self-audit/${taskId}/sse`);
  const { data: task, refetch } = useQuery<SelfAuditTaskInfo>({
    queryKey: ['self-audit', taskId],
    queryFn: () => getSelfAudit(taskId),
    enabled: !!taskId,
  });
  const prevComplete = useRef(false);

  useEffect(() => {
    if (sse.isComplete && !prevComplete.current) {
      prevComplete.current = true;
      const timer = setTimeout(() => refetch(), 500);
      return () => clearTimeout(timer);
    }
  }, [sse.isComplete, refetch]);

  // Loading / running state
  const isLoading = task?.status === 'queued' || task?.status === 'running' || (!task?.audit_report && !sse.isComplete);
  if (isLoading && taskId) {
    return (
      <div className="max-w-2xl mx-auto mt-12">
        <ProgressPanel stage={sse.stage} message={sse.message} percent={sse.percent} error={sse.error} />
      </div>
    );
  }

  // Failed state
  if (task?.status === 'failed') {
    return (
      <div className="max-w-2xl mx-auto mt-12">
        <ProgressPanel stage="" message="" percent={0} error={task.error || '审验失败'} />
      </div>
    );
  }

  if (!task) return null;

  const report = task.audit_report;
  const matches = report?.matches ?? [];

  return (
    <div>
      <h1 className="text-xl font-bold mb-1">自资质审验</h1>
      <p className="text-sm text-gray-500 mb-6">
        {task.tender_name}
        {task.enterprise_names?.length > 0 && (
          <span> — {task.enterprise_names.join('、')}</span>
        )}
      </p>

      {/* Scoring summary */}
      {report && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>审验评分</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="text-center">
                <p className="text-2xl font-bold text-green-600">{report.satisfied_count}</p>
                <p className="text-xs text-gray-500">满足</p>
              </div>
              <div className="text-center">
                <p className="text-2xl font-bold text-yellow-600">{report.partial_count}</p>
                <p className="text-xs text-gray-500">部分满足</p>
              </div>
              <div className="text-center">
                <p className="text-2xl font-bold text-red-600">{report.fatal_count}</p>
                <p className="text-xs text-gray-500">废标风险</p>
              </div>
              <div className="text-center">
                <p className="text-2xl font-bold text-blue-600">
                  {report.total_score}<span className="text-sm text-gray-400">/{report.max_score}</span>
                </p>
                <p className="text-xs text-gray-500">总分</p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Match results */}
      {matches.length > 0 && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>审查明细 <span className="text-gray-400 font-normal text-sm ml-1">（共 {matches.length} 项）</span></CardTitle>
          </CardHeader>
          <CardContent>
            {matches.map((m, i) => (
              <MatchRow key={m.requirement_id || i} match={m} />
            ))}
          </CardContent>
        </Card>
      )}

      {/* Q&A advice */}
      {report?.qa_advice && (
        <Card>
          <CardHeader>
            <CardTitle>问答建议</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">
              {report.qa_advice}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

/* ---------- page router ---------- */

export default function SelfAudit() {
  const { taskId } = useParams<{ taskId: string }>();

  if (!taskId) {
    return <UploadForm />;
  }

  return <ResultsView taskId={taskId} />;
}
