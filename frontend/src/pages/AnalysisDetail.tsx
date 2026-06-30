import { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';
import { useSSE } from '@/hooks/useSSE';
import { useAnalysis } from '@/hooks/useAnalysis';
import { Button } from '@/components/ui/button';
import ProgressPanel from '@/components/analysis/ProgressPanel';
import ReportSummary from '@/components/analysis/ReportSummary';
import HitDimensionCard from '@/components/analysis/HitDimensionCard';
import HiddenRequirementCard from '@/components/analysis/HiddenRequirementCard';
import ExperiencePanel from '@/components/analysis/ExperiencePanel';
import WrongDimensionCard from '@/components/feedback/WrongDimensionCard';
import MissedDimensionForm from '@/components/feedback/MissedDimensionForm';
import { submitFeedback, approvePatterns } from '@/api/client';
import type { DimensionFinding, CandidatePattern } from '@/types';

export default function AnalysisDetail() {
  const { taskId } = useParams<{ taskId: string }>();
  const sse = useSSE(taskId ?? null);
  const { data: task, refetch } = useAnalysis(taskId);
  const prevComplete = useRef(false);

  // Refetch report when SSE signals completion
  useEffect(() => {
    if (sse.isComplete && !prevComplete.current) {
      prevComplete.current = true;
      const timer = setTimeout(() => refetch(), 500);
      return () => clearTimeout(timer);
    }
  }, [sse.isComplete, refetch]);

  // Local feedback state
  const [wrongDims, setWrongDims] = useState<{ dim: DimensionFinding; reason: string }[]>([]);
  const [missedDims, setMissedDims] = useState<{
    name: string; category: string; requirement_type: '实质性' | '评分项' | '信息性';
    find_hints: string[]; locate_in: string[];
  }[]>([]);
  const [feedbackSubmitted, setFeedbackSubmitted] = useState(false);
  const [patterns, setPatterns] = useState<CandidatePattern[]>([]);
  const [extractionStatus, setExtractionStatus] = useState<'ok' | 'llm_unavailable' | 'no_patterns'>('ok');
  const [submitting, setSubmitting] = useState(false);
  const [hitExpanded, setHitExpanded] = useState(true);
  const [hiddenExpanded, setHiddenExpanded] = useState(true);

  const handleMarkWrong = (dim: DimensionFinding) => {
    setWrongDims(prev => [...prev, { dim, reason: '' }]);
  };
  const handleUndoWrong = (index: number) => {
    setWrongDims(prev => prev.filter((_, i) => i !== index));
  };
  const addMissedDim = () => {
    setMissedDims(prev => [...prev, { name: '', category: '商务', requirement_type: '信息性', find_hints: [], locate_in: [] }]);
  };

  const handleSubmitFeedback = async () => {
    if (!taskId) return;
    setSubmitting(true);
    try {
      const result = await submitFeedback(taskId, {
        wrong: wrongDims.map(w => ({ dim_id: w.dim.dimension_id, reason: w.reason })),
        missed: missedDims.filter(m => m.name.trim()),
      });
      setPatterns(result.patterns);
      setExtractionStatus(result.extraction_status);
      setFeedbackSubmitted(true);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '提交失败';
      alert('提交失败: ' + msg);
    } finally {
      setSubmitting(false);
    }
  };

  // Loading state: show progress
  const isLoading = task?.status === 'queued' || task?.status === 'running' || (!task?.report && !sse.isComplete);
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
        <ProgressPanel stage="" message="" percent={0} error={task.error || '分析失败'} />
      </div>
    );
  }

  if (!task) return null;

  const hitDims = task.report?.dimensions?.filter(d => d.found) || [];

  return (
    <div>
      <h1 className="text-xl font-bold mb-1">{task.doc_names?.join(', ')}</h1>
      <p className="text-sm text-gray-500 mb-6">📅 {task.created_at ? new Date(task.created_at).toLocaleString('zh-CN') : ''}</p>

      <ReportSummary
        hit={task.dimension_hit ?? 0}
        wrong={wrongDims.length}
        missed={missedDims.length + (task.report?.missing_dimensions?.length || 0)}
        conflicts={task.report?.conflicts?.length || 0}
      />

      <ExperiencePanel experiences={task.report?.experiences_used || []} />

      {/* ✅ Hit dimensions */}
      <div className="mt-6">
        <h3
          className="font-semibold text-sm text-gray-700 mb-3 cursor-pointer select-none flex items-center gap-1.5 hover:text-gray-900"
          onClick={() => setHitExpanded(!hitExpanded)}
        >
          <span className="text-xs">{hitExpanded ? '▼' : '▶'}</span>
          ✅ 已命中维度 <span className="text-gray-400 font-normal ml-1">（共 {hitDims.length} 项）</span>
        </h3>
        {hitExpanded && (
          <div className="space-y-3">
            {hitDims.map(dim => (
              <HitDimensionCard key={dim.dimension_id} dim={dim}
                onMarkWrong={wrongDims.some(w => w.dim.dimension_id === dim.dimension_id) ? undefined : handleMarkWrong}
              />
            ))}
          </div>
        )}
      </div>

      {/* ⚖️ Hidden requirements */}
      {task.report?.hidden_dimensions && task.report.hidden_dimensions.length > 0 && (
        <div className="mt-6">
          <h3
            className="font-semibold text-sm text-gray-700 mb-3 cursor-pointer select-none flex items-center gap-1.5 hover:text-gray-900"
            onClick={() => setHiddenExpanded(!hiddenExpanded)}
          >
            <span className="text-xs">{hiddenExpanded ? '▼' : '▶'}</span>
            ⚖️ 隐藏应标要求 <span className="text-gray-400 font-normal ml-1">（共 {task.report.hidden_dimensions.length} 项）</span>
          </h3>
          {hiddenExpanded && (
            <div className="space-y-3">
              {task.report.hidden_dimensions.map(item => (
                <HiddenRequirementCard key={item.dimension_id} item={item} />
              ))}
            </div>
          )}
        </div>
      )}

      {/* ❌ Wrong dimensions */}
      {wrongDims.length > 0 && (
        <div className="mt-6">
          <h3 className="font-semibold text-sm text-gray-700 mb-3">❌ 已标记为错误 <span className="text-gray-400 font-normal ml-1">（共 {wrongDims.length} 项）</span></h3>
          <div className="space-y-3">
            {wrongDims.map((w, i) => (
              <WrongDimensionCard key={w.dim.dimension_id} dim={w.dim} reason={w.reason}
                onReasonChange={(reason) => setWrongDims(prev => prev.map((item, idx) => idx === i ? { ...item, reason } : item))}
                onUndo={() => handleUndoWrong(i)} />
            ))}
          </div>
        </div>
      )}

      {/* ⚠️ Missed dimensions */}
      <div className="mt-6">
        <h3 className="font-semibold text-sm text-gray-700 mb-3">⚠️ 遗漏的维度 <span className="text-gray-400 font-normal ml-1">（共 {missedDims.length} 项）</span></h3>
        <div className="space-y-3">
          {missedDims.map((m, i) => (
            <MissedDimensionForm key={i} index={i} data={m}
              onChange={(data) => setMissedDims(prev => prev.map((item, idx) => idx === i ? data : item))}
              onRemove={() => setMissedDims(prev => prev.filter((_, idx) => idx !== i))} />
          ))}
          <Button variant="outline" size="sm" className="border-dashed w-full text-gray-500" onClick={addMissedDim}>
            + 再添加一项遗漏维度
          </Button>
        </div>
      </div>

      {/* System-detected missing dimensions */}
      {task.report?.missing_dimensions && task.report.missing_dimensions.length > 0 && (
        <div className="mt-4">
          <p className="text-xs text-gray-500 mb-2">系统检测到以下维度未在文档中找到匹配：</p>
          <div className="flex flex-wrap gap-1.5">
            {task.report.missing_dimensions.map(dimId => (
              <span key={dimId} className="text-xs bg-yellow-100 text-yellow-700 px-2 py-0.5 rounded-full">{dimId}</span>
            ))}
          </div>
        </div>
      )}

      {/* Submit feedback */}
      {!feedbackSubmitted && (
        <div className="mt-8 pt-4 border-t flex items-center justify-end gap-3">
          <Button variant="outline">💾 暂存草稿</Button>
          <Button className="bg-blue-600 hover:bg-blue-700" onClick={handleSubmitFeedback}
            disabled={submitting || (wrongDims.length === 0 && missedDims.filter(m => m.name.trim()).length === 0)}>
            {submitting ? '提交中...' : '📤 提交反馈，训练系统'}
          </Button>
        </div>
      )}

      {/* Candidate patterns review */}
      {feedbackSubmitted && patterns.length > 0 && (
        <div className="mt-8 p-4 bg-blue-50 border border-blue-200 rounded-lg">
          <h3 className="font-semibold text-sm text-blue-800 mb-3">🤖 LLM 提炼的候选模式 — 请审核</h3>
          <div className="space-y-2 mb-4">
            {patterns.map((p, i) => (
              <div key={i} className="bg-white rounded p-3 text-sm">
                <div className="flex items-center gap-2 mb-1"><span className="font-semibold">{p.dimension_name}</span></div>
                <p className="text-xs text-gray-500">关键词: {p.find_hints.join(', ')}</p>
                <p className="text-xs text-gray-500">定位: {p.locate_in.join(', ') || '(未指定)'}</p>
                <p className="text-xs text-gray-400 mt-1">理由: {p.reason}</p>
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" size="sm" onClick={async () => {
              await approvePatterns(taskId!, { approved: [], rejected: patterns.map((_, i) => i) });
              setPatterns([]);
            }}>全部拒绝</Button>
            <Button size="sm" onClick={async () => {
              await approvePatterns(taskId!, { approved: patterns.map((_, i) => i), rejected: [] });
              setPatterns([]);
            }}>全部批准</Button>
          </div>
        </div>
      )}

      {feedbackSubmitted && patterns.length === 0 && extractionStatus === 'llm_unavailable' && (
        <div className="mt-8 p-4 bg-yellow-50 border border-yellow-200 rounded-lg text-center">
          <p className="text-sm text-yellow-700">⚠️ 反馈已提交，但 LLM 服务未配置，无法提炼候选模式。</p>
          <p className="text-xs text-yellow-600 mt-1">请检查：1) 是否设置了 BIDAGENT_API_KEY 环境变量，2) 是否重启了后端服务。</p>
        </div>
      )}
      {feedbackSubmitted && patterns.length === 0 && extractionStatus !== 'llm_unavailable' && (
        <div className="mt-8 p-4 bg-gray-50 border rounded-lg text-center">
          <p className="text-sm text-gray-500">✅ 反馈已提交，未提炼出新候选模式</p>
        </div>
      )}
    </div>
  );
}
