const BASE = '/api';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${url}`, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail || `HTTP ${resp.status}`);
  }
  return resp.json();
}

export async function createAnalysis(files: File[]): Promise<{ task_id: string; status: string }> {
  const form = new FormData();
  files.forEach(f => form.append('files', f));
  const resp = await fetch(`${BASE}/analysis`, { method: 'POST', body: form });
  if (!resp.ok) throw new Error('上传失败');
  return resp.json();
}

export async function getAnalysis(taskId: string): Promise<import('@/types').TaskInfo> {
  return request(`/analysis/${taskId}`);
}

export async function submitFeedback(
  taskId: string,
  body: import('@/types').FeedbackRequest,
): Promise<import('@/types').PatternsResponse> {
  return request(`/analysis/${taskId}/feedback`, { method: 'POST', body: JSON.stringify(body) });
}

export async function getPatterns(taskId: string): Promise<import('@/types').PatternsResponse> {
  return request(`/analysis/${taskId}/patterns`);
}

export async function approvePatterns(
  taskId: string,
  body: import('@/types').PatternApproveRequest,
): Promise<{ ok: boolean }> {
  return request(`/analysis/${taskId}/patterns/approve`, { method: 'POST', body: JSON.stringify(body) });
}

export async function listTasks(page = 1, limit = 20, q = ''): Promise<import('@/types').TaskListResponse> {
  const params = new URLSearchParams({ page: String(page), limit: String(limit) });
  if (q) params.set('q', q);
  return request(`/tasks?${params}`);
}

export async function deleteTask(taskId: string): Promise<{ ok: boolean }> {
  return request(`/tasks/${taskId}`, { method: 'DELETE' });
}

export async function listDimensions(source = ''): Promise<import('@/types').DimensionSpec[]> {
  const params = source ? `?source=${source}` : '';
  return request(`/dimensions${params}`);
}

export async function createDimension(body: import('@/types').DimensionCreate): Promise<import('@/types').DimensionSpec> {
  return request('/dimensions', { method: 'POST', body: JSON.stringify(body) });
}

export async function updateDimension(id: string, body: import('@/types').DimensionUpdate): Promise<import('@/types').DimensionSpec> {
  return request(`/dimensions/${id}`, { method: 'PUT', body: JSON.stringify(body) });
}

export async function deleteDimension(id: string): Promise<{ ok: boolean }> {
  return request(`/dimensions/${id}`, { method: 'DELETE' });
}

// ---- Experience Knowledge Base ----

export async function listExperience(params?: { category?: string; search?: string }): Promise<import('@/types').ExperienceItem[]> {
  const qs = new URLSearchParams();
  if (params?.category) qs.set('category', params.category);
  if (params?.search) qs.set('search', params.search);
  return request(`/experience?${qs}`);
}

export async function getExperience(id: string): Promise<import('@/types').ExperienceItem> {
  return request(`/experience/${id}`);
}

export async function createExperience(data: import('@/types').ExperienceCreate): Promise<import('@/types').ExperienceItem> {
  return request('/experience', { method: 'POST', body: JSON.stringify(data) });
}

export async function updateExperience(id: string, data: Partial<import('@/types').ExperienceCreate>): Promise<import('@/types').ExperienceItem> {
  return request(`/experience/${id}`, { method: 'PUT', body: JSON.stringify(data) });
}

export async function deleteExperience(id: string): Promise<{ ok: boolean }> {
  return request(`/experience/${id}`, { method: 'DELETE' });
}

export async function extractStandards(taskId: string): Promise<{ standards: any[]; message: string }> {
  return request('/experience/extract-standards', { method: 'POST', body: JSON.stringify({ task_id: taskId }) });
}

export async function batchSaveToKnowledge(ids: string[]): Promise<{ ok: boolean; saved: number }> {
  return request('/experience/batch-save', { method: 'POST', body: JSON.stringify({ ids }) });
}

// ---- Self-Audit (Step 3, nested under analysis) ----

export async function createSelfAudit(taskId: string, files: File[]): Promise<import('@/types').SelfAuditTaskInfo> {
  const form = new FormData();
  for (const f of files) form.append('files', f);
  const res = await fetch(`${BASE}/analysis/${taskId}/self-audit`, { method: 'POST', body: form });
  if (!res.ok) throw new Error('Upload failed');
  return res.json();
}

export async function getSelfAudit(taskId: string): Promise<import('@/types').SelfAuditTaskInfo> {
  return request(`/analysis/${taskId}/self-audit`);
}
