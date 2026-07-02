import { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useSSE } from '@/hooks/useSSE';
import { useAnalysis } from '@/hooks/useAnalysis';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import ProgressPanel from '@/components/analysis/ProgressPanel';
import ReportSummary from '@/components/analysis/ReportSummary';
import ExperiencePanel from '@/components/analysis/ExperiencePanel';
import HitDimensionCard from '@/components/analysis/HitDimensionCard';
import HiddenRequirementCard from '@/components/analysis/HiddenRequirementCard';

import WrongDimensionCard from '@/components/feedback/WrongDimensionCard';
import MissedDimensionForm from '@/components/feedback/MissedDimensionForm';
import { submitFeedback, approvePatterns, createSelfAudit, getSelfAudit, extractStandards, createExperience } from '@/api/client';
import type { DimensionFinding, CandidatePattern, SelfAuditTaskInfo, AuditMatch } from '@/types';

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

  // ── 自资质审验 ──────────────────────────────────────
  const saSSE = useSSE(taskId ?? null, taskId ? `/api/analysis/${taskId}/self-audit/sse` : undefined);
  const { data: selfAuditTask, refetch: refetchSelfAudit } = useQuery<SelfAuditTaskInfo>({
    queryKey: ['self-audit', taskId],
    queryFn: () => getSelfAudit(taskId!),
    enabled: !!taskId && task?.status === 'completed',
  });
  const saPrevComplete = useRef(false);
  useEffect(() => {
    if (saSSE.isComplete && !saPrevComplete.current) {
      saPrevComplete.current = true;
      const timer = setTimeout(() => refetchSelfAudit(), 500);
      return () => clearTimeout(timer);
    }
  }, [saSSE.isComplete, refetchSelfAudit]);

  const [enterpriseFiles, setEnterpriseFiles] = useState<File[]>([]);
  const [saSubmitting, setSaSubmitting] = useState(false);
  const [saError, setSaError] = useState<string | null>(null);
  const enterpriseInputRef = useRef<HTMLInputElement>(null);

  // ── 提炼标准 ──────────────────────────────────────
  const [extractingStandards, setExtractingStandards] = useState(false);
  const [extractedStandards, setExtractedStandards] = useState<Array<{ standard: string; source: string; category: string }>>([]);
  const [standardsError, setStandardsError] = useState<string | null>(null);
  const [savingStandardIds, setSavingStandardIds] = useState<Set<number>>(new Set());

  const handleExtractStandards = async () => {
    const docId = task?.report?.doc_id;
    if (!docId) return;
    setExtractingStandards(true);
    setStandardsError(null);
    try {
      const result = await extractStandards(docId);
      setExtractedStandards(result.standards.map((s: any) => ({
        standard: s.standard || '',
        source: s.source || '',
        category: s.category || '商务',
        id: s.id,
      })));
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '提取失败';
      setStandardsError(msg);
    } finally {
      setExtractingStandards(false);
    }
  };

  const handleSaveStandard = async (index: number) => {
    const s = extractedStandards[index];
    if (!s) return;
    setSavingStandardIds(prev => new Set(prev).add(index));
    try {
      await createExperience({ standard: s.standard, source: s.source, category: s.category });
      setSavingStandardIds(prev => {
        const next = new Set(prev);
        next.delete(index);
        return next;
      });
      // Mark as saved visually
      setExtractedStandards(prev => prev.map((item, i) => i === index ? { ...item, saved: true as any } : item));
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '保存失败';
      alert('保存失败: ' + msg);
      setSavingStandardIds(prev => {
        const next = new Set(prev);
        next.delete(index);
        return next;
      });
    }
  };

  const handleStartSelfAudit = async () => {
    if (!taskId || enterpriseFiles.length === 0) return;
    setSaSubmitting(true);
    setSaError(null);
    try {
      saPrevComplete.current = false;
      await createSelfAudit(taskId, enterpriseFiles);
      refetchSelfAudit();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '上传失败';
      setSaError(msg);
    } finally {
      setSaSubmitting(false);
    }
  };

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


      {/* 📝 Experience Knowledge Base */}
      {task.status === 'completed' && (
        <div className="mt-6">
          <ExperiencePanel
            contextDimensions={(task.report?.dimensions || [])
              .filter(d => d.found)
              .map(d => ({ dimension_name: d.dimension_name, category: d.category }))
            }
          />
        </div>
      )}

      {/* 🧠 提炼标准 */}
      {task.status === 'completed' && task.report && (
        <div className="mt-6">
          <h3 className="font-semibold text-sm text-gray-700 mb-3 flex items-center gap-1.5">
            🧠 提炼标准
          </h3>

          {extractedStandards.length === 0 && (
            <div className="border-2 border-dashed rounded-lg p-4 text-center border-gray-300">
              <p className="text-sm text-gray-500 mb-3">
                从本次分析结果中提炼可复用的"当...应..."标准，沉淀到审核标准库
              </p>
              <Button
                size="sm"
                className="bg-purple-600 hover:bg-purple-700"
                onClick={handleExtractStandards}
                disabled={extractingStandards}
              >
                {extractingStandards ? '提炼中...' : '🧠 从本次分析提炼标准'}
              </Button>
              {standardsError && (
                <p className="text-xs text-red-500 mt-2">{standardsError}</p>
              )}
            </div>
          )}

          {extractedStandards.length > 0 && (
            <div>
              <p className="text-xs text-gray-400 mb-2">已提炼 {extractedStandards.length} 条标准</p>
              <div className="space-y-2">
                {extractedStandards.map((s, i) => {
                  const saved = (s as any).saved;
                  return (
                    <Card key={i} className={saved ? 'bg-green-50/40' : ''}>
                      <CardContent className="p-3">
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex-1 min-w-0">
                            <p className="text-sm text-gray-800">{s.standard}</p>
                            <p className="text-xs text-gray-400 mt-1">
                              {s.source && <span>来源: {s.source}</span>}
                              {s.source && s.category && <span className="mx-1">·</span>}
                              {s.category && <span>分类: {s.category}</span>}
                            </p>
                          </div>
                          {saved ? (
                            <span className="text-xs text-green-600 flex-shrink-0 mt-1">✅ 已保存</span>
                          ) : (
                            <Button
                              variant="outline"
                              size="sm"
                              className="text-xs flex-shrink-0"
                              onClick={() => handleSaveStandard(i)}
                              disabled={savingStandardIds.has(i)}
                            >
                              {savingStandardIds.has(i) ? '保存中...' : '💾 保存到知识库'}
                            </Button>
                          )}
                        </div>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
              <div className="mt-3 flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleExtractStandards}
                  disabled={extractingStandards}
                >
                  {extractingStandards ? '提炼中...' : '🔄 重新提炼'}
                </Button>
              </div>
            </div>
          )}
        </div>
      )}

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
                taskId={taskId}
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
                <HiddenRequirementCard key={item.dimension_id} item={item} taskId={taskId} />
              ))}
            </div>
          )}
        </div>
      )}

      {/* ⚖️ 自资质审验 */}
      {task.status === 'completed' && (
        <div className="mt-6 border-t pt-4" style={{ borderColor: '#e5e7eb' }}>
          <h3 className="font-semibold text-sm text-gray-700 mb-3 flex items-center gap-1.5">
            ⚖️ 自资质审验
          </h3>

          {/* Self-audit loading / running */}
          {(selfAuditTask?.status === 'queued' || selfAuditTask?.status === 'running' || (!selfAuditTask?.audit_report && saSSE.stage && !saSSE.isComplete && !saSSE.error)) && (
            <ProgressPanel stage={saSSE.stage} message={saSSE.message} percent={saSSE.percent} error={saSSE.error} />
          )}

          {/* Self-audit failed */}
          {selfAuditTask?.status === 'failed' && (
            <div className="p-3 bg-red-50 border border-red-200 rounded text-sm text-red-600 mb-2">
              自审失败: {selfAuditTask.error || '未知错误'}
            </div>
          )}

          {/* Self-audit results */}
          {selfAuditTask?.status === 'completed' && selfAuditTask.audit_report && (
            <div>
              {/* Scoring summary */}
              <Card className="mb-4">
                <CardHeader>
                  <CardTitle>审验评分</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                    <div className="text-center">
                      <p className="text-2xl font-bold text-green-600">{selfAuditTask.satisfied_count}</p>
                      <p className="text-xs text-gray-500">满足</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold text-yellow-600">{(selfAuditTask.audit_report as any).partial_count ?? 0}</p>
                      <p className="text-xs text-gray-500">部分满足</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold text-red-600">{selfAuditTask.fatal_count}</p>
                      <p className="text-xs text-gray-500">废标风险</p>
                    </div>
                    <div className="text-center">
                      <p className="text-2xl font-bold text-blue-600">
                        {selfAuditTask.total_score}<span className="text-sm text-gray-400">/{selfAuditTask.max_score}</span>
                      </p>
                      <p className="text-xs text-gray-500">总分</p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Match results */}
              {selfAuditTask.audit_report.matches && selfAuditTask.audit_report.matches.length > 0 && (
                <Card className="mb-4">
                  <CardHeader>
                    <CardTitle>审查明细 <span className="text-gray-400 font-normal text-sm ml-1">（共 {selfAuditTask.audit_report.matches.length} 项）</span></CardTitle>
                  </CardHeader>
                  <CardContent>
                    {selfAuditTask.audit_report.matches.map((m: AuditMatch, i: number) => {
                      const levelVariant: Record<string, 'default' | 'secondary' | 'destructive' | 'outline' | 'ghost'> = {
                        '满足': 'default', '部分满足': 'secondary', '不满足': 'destructive', '不确定': 'outline',
                      };
                      const levelIcon: Record<string, string> = {
                        '满足': '✅', '部分满足': '⚠️', '不满足': '❌', '不确定': '❓',
                      };
                      const riskVariant: Record<string, 'default' | 'secondary' | 'destructive' | 'outline' | 'ghost'> = {
                        '废标风险': 'destructive', '失分风险': 'secondary', '正常': 'outline',
                      };
                      return (
                        <div key={m.requirement_id || i} className="flex items-start gap-3 py-3 px-1 border-b border-gray-100 last:border-b-0">
                          <span className="text-lg mt-0.5 shrink-0">{levelIcon[m.level] ?? '❓'}</span>
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 flex-wrap mb-0.5">
                              <span className="text-xs font-mono text-gray-400">{m.requirement_id}</span>
                              <Badge variant={levelVariant[m.level] ?? 'outline'}>{m.level}</Badge>
                              <Badge variant={riskVariant[m.risk_flag] ?? 'outline'}>{m.risk_flag}</Badge>
                              <Badge variant="ghost" className="text-gray-500">{m.requirement_type}</Badge>
                            </div>
                            <p className="text-sm text-gray-800">{m.requirement_text}</p>
                            {m.gap && (
                              <p className="text-xs text-gray-500 mt-1">
                                <span className="font-medium">差距说明：</span>{m.gap}
                              </p>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </CardContent>
                </Card>
              )}

              {/* Q&A advice */}
              {selfAuditTask.audit_report.qa_advice && (
                <Card>
                  <CardHeader>
                    <CardTitle>问答建议</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="text-sm text-gray-700 whitespace-pre-wrap leading-relaxed">
                      {selfAuditTask.audit_report.qa_advice}
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>
          )}

          {/* Upload form (no self-audit yet, and not currently running) */}
          {!selfAuditTask && (
            <div className="border-2 border-dashed rounded-lg p-6 text-center border-gray-300 hover:border-gray-400 transition-colors">
              <p className="text-sm text-gray-500 mb-3">上传企业资质文件进行自资质审验</p>
              <p className="text-xs text-gray-400 mb-3">支持 PDF / DOC / DOCX / XLS / XLSX（可多选）</p>

              <div className="max-h-36 overflow-auto mb-3">
                {enterpriseFiles.map((f, i) => (
                  <div key={i} className="flex items-center justify-between text-sm bg-gray-50 rounded px-3 py-1.5 mb-1">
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

              <div className="flex items-center justify-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => enterpriseInputRef.current?.click()}
                >
                  选择文件
                </Button>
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
                <Button
                  size="sm"
                  className="bg-blue-600 hover:bg-blue-700"
                  onClick={handleStartSelfAudit}
                  disabled={saSubmitting || enterpriseFiles.length === 0}
                >
                  {saSubmitting ? '提交中...' : '开始审查'}
                </Button>
              </div>

              {saError && (
                <div className="mt-3 p-2 bg-red-50 border border-red-200 rounded text-sm text-red-600">
                  {saError}
                </div>
              )}
            </div>
          )}

          {/* Re-show upload section on top of completed results for re-audit */}
          {selfAuditTask?.status === 'completed' && (
            <details className="mt-3">
              <summary className="text-xs text-gray-400 cursor-pointer hover:text-gray-600">重新审查 (上传新的企业文件)</summary>
              <div className="border-2 border-dashed rounded-lg p-4 text-center border-gray-300 mt-2">
                <div className="max-h-36 overflow-auto mb-3">
                  {enterpriseFiles.map((f, i) => (
                    <div key={i} className="flex items-center justify-between text-sm bg-gray-50 rounded px-3 py-1.5 mb-1">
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
                <div className="flex items-center justify-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => enterpriseInputRef.current?.click()}
                  >
                    选择文件
                  </Button>
                  <Button
                    size="sm"
                    className="bg-blue-600 hover:bg-blue-700"
                    onClick={handleStartSelfAudit}
                    disabled={saSubmitting || enterpriseFiles.length === 0}
                  >
                    {saSubmitting ? '提交中...' : '重新审查'}
                  </Button>
                </div>
                {saError && (
                  <div className="mt-3 p-2 bg-red-50 border border-red-200 rounded text-sm text-red-600">
                    {saError}
                  </div>
                )}
              </div>
            </details>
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
