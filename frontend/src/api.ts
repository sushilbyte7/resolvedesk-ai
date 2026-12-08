export interface Customer { id: number; name: string; email: string; city: string }
export interface Message { id: number; kind: 'customer' | 'agent' | 'ai_draft' | 'internal_note'; author: string; body: string; created_at: string }
export interface Ticket {
  id: number; subject: string; preview: string; body?: string;
  category: string; priority: string; status: string; sentiment: string;
  assignee: string; assignee_username: string; customer: Customer; created_at: string; resolved_at: string | null;
  predicted_category: string; predicted_priority: string; prediction_confidence: number | null;
  messages?: Message[]; resolution_hours?: number | null;
  sla: Sla; csat_rating: number | null; csat_comment: string;
  ai_suggestions_generated?: number; ai_suggestions_used?: number;
}
export interface Suggestion {
  text: string; mode: 'extractive' | 'gemini'; confidence: number;
  retriever: string; embedding_model: string | null;
  sources: { kind: string; id: number; title: string; score: number }[];
}
export interface Similar { id: number; title: string; score: number; resolution_hours: number | null }
export interface User { username: string; name: string; email: string }
export interface SimilarResponse { retriever: string; results: Similar[] }
export interface EvalResultRow {
  question: string; ground_truth: string; answer: string;
  sources: { kind: string; id: number; title: string; score: number; relevant: boolean }[];
  faithfulness: number; answer_relevancy: number;
  context_precision: number; context_recall: number;
}
export interface EvalRunData {
  id: number; created_at: string; method: string; retriever: string;
  embedding_model: string;
  metrics: { faithfulness: number; answer_relevancy: number;
    context_precision: number; context_recall: number; questions: number };
  results: EvalResultRow[];
}
export interface EvalLatest { run: EvalRunData | null; runs_total: number }
export interface Article { id: number; title: string; category: string; body: string; updated_at: string; indexed_at: string | null }
export interface Sla {
  policy_hours: number; deadline: string;
  state: 'met' | 'breached' | 'due_soon' | 'on_track';
  minutes_left: number | null; first_response_at: string | null;
}
export interface Macro { id: number; title: string; body: string; category: string; created_at: string }
export interface CustomerAskResult {
  ask_id: number; deflected_candidate: boolean; answer?: string;
  sources?: { id: number; title: string; score: number }[];
  confidence: number; retriever?: string; ticket_id?: number; message?: string;
}
export interface CustomerTicket {
  id: number; subject: string; status: string; created_at: string;
  resolved_at: string | null; csat_rating: number | null; messages: Message[];
}
export interface Analytics {
  total: number; open: number; pending: number; resolved: number;
  avg_resolution_hours: number | null; median_resolution_hours: number | null;
  by_category: { category: string; count: number }[];
  by_priority: { priority: string; count: number }[];
  volume_by_day: { date: string; count: number }[];
  ai_suggestions_generated: number; ai_suggestions_used: number;
  ai_usage_rate: number | null;
  resolution_by_category: { category: string; avg_hours: number }[];
  deflection_rate: number | null; deflected_count: number; customer_asks_settled: number;
  sla_compliance_rate: number | null; sla_breached_count: number; sla_met_count: number;
  csat_average: number | null; csat_count: number;
}

const TOKEN_KEY = 'resolvedesk-token';

export const auth = {
  token: () => localStorage.getItem(TOKEN_KEY),
  save: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

// App registers a handler so any 401 (expired/deleted token) drops the
// user back to the login page instead of showing broken screens.
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = auth.token();
  const res = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Token ${token}` } : {}),
      ...options?.headers,
    },
  });
  if (res.status === 401 && !path.includes('/auth/login/')) {
    auth.clear();
    onUnauthorized?.();
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

async function publicRequest<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options?.headers },
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const customerApi = {
  ask: (name: string, email: string, question: string) =>
    publicRequest<CustomerAskResult>('/api/customer/ask/', {
      method: 'POST', body: JSON.stringify({ name, email, question }),
    }),
  settle: (askId: number, email: string, solved: boolean) =>
    publicRequest<{ outcome: string; ticket_id: number | null }>(
      `/api/customer/ask/${askId}/settle/`,
      { method: 'POST', body: JSON.stringify({ email, solved }) }),
  ticket: (id: number, email: string) =>
    publicRequest<CustomerTicket>(
      `/api/customer/tickets/${id}/?email=${encodeURIComponent(email)}`),
  csat: (id: number, email: string, rating: number, comment: string) =>
    publicRequest<{ ok: boolean }>(`/api/customer/tickets/${id}/csat/`, {
      method: 'POST', body: JSON.stringify({ email, rating, comment }),
    }),
};

export const api = {
  login: (username: string, password: string) =>
    request<{ token: string; user: User }>('/api/auth/login/', {
      method: 'POST', body: JSON.stringify({ username, password }),
    }),
  logout: () => request<{ ok: boolean }>('/api/auth/logout/', { method: 'POST', body: '{}' }),
  me: () => request<User>('/api/auth/me/'),
  agents: () => request<User[]>('/api/agents/'),
  tickets: (params: Record<string, string>) =>
    request<Ticket[]>(`/api/tickets/?${new URLSearchParams(params)}`),
  ticket: (id: number) => request<Ticket>(`/api/tickets/${id}/`),
  createTicket: (data: Record<string, string>) =>
    request<Ticket>('/api/tickets/', { method: 'POST', body: JSON.stringify(data) }),
  reply: (id: number, body: string, usedAi: boolean) =>
    request<Message>(`/api/tickets/${id}/reply/`, {
      method: 'POST', body: JSON.stringify({ body, used_ai_suggestion: usedAi }),
    }),
  resolve: (id: number) => request<Ticket>(`/api/tickets/${id}/resolve/`, { method: 'POST', body: '{}' }),
  reopen: (id: number) => request<Ticket>(`/api/tickets/${id}/reopen/`, { method: 'POST', body: '{}' }),
  assign: (id: number, assignee: string) =>
    request<Ticket>(`/api/tickets/${id}/assign/`, { method: 'POST', body: JSON.stringify({ assignee }) }),
  suggestion: (id: number) => request<Suggestion>(`/api/tickets/${id}/suggestion/`),
  similar: (id: number) => request<SimilarResponse>(`/api/tickets/${id}/similar/`),
  evalLatest: () => request<EvalLatest>('/api/eval/latest/'),
  evalRun: () => request<EvalLatest>('/api/eval/run/', { method: 'POST', body: '{}' }),
  analytics: () => request<Analytics>('/api/analytics/'),
  kb: () => request<Article[]>('/api/kb/'),
  note: (id: number, body: string) =>
    request<Message>(`/api/tickets/${id}/note/`, {
      method: 'POST', body: JSON.stringify({ body }),
    }),
  macros: () => request<Macro[]>('/api/macros/'),
  createMacro: (data: { title: string; body: string; category: string }) =>
    request<Macro>('/api/macros/', { method: 'POST', body: JSON.stringify(data) }),
  deleteMacro: (id: number) =>
    request<{ ok: boolean }>(`/api/macros/${id}/`, { method: 'DELETE' }),
  createArticle: (data: { title: string; category: string; body: string }) =>
    request<Article>('/api/kb/create/', { method: 'POST', body: JSON.stringify(data) }),
  updateArticle: (id: number, data: { title: string; category: string; body: string }) =>
    request<Article>(`/api/kb/${id}/`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteArticle: (id: number) =>
    request<{ ok: boolean }>(`/api/kb/${id}/`, { method: 'DELETE' }),
};
