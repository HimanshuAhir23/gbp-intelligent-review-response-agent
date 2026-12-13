import axios from 'axios';
import type {
  Brand,
  BulkGenerationJob,
  Business,
  DashboardMetrics,
  GeneratedResponse,
  ImportBatch,
  PaginatedResponse,
  ResponseHistoryItem,
  Review,
  UniquenessConfig,
} from '../types';

const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('gbp_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('gbp_access_token');
      window.dispatchEvent(new Event('gbp-auth-required'));
    }
    return Promise.reject(err);
  }
);

export const authApi = {
  login: (username: string, password: string) =>
    api.post<{ access: string; refresh: string }>('/auth/token/', { username, password }).then((r) => {
      localStorage.setItem('gbp_access_token', r.data.access);
      localStorage.setItem('gbp_refresh_token', r.data.refresh);
      return r.data;
    }),
  logout: () => {
    localStorage.removeItem('gbp_access_token');
    localStorage.removeItem('gbp_refresh_token');
  },
};

export const dashboardApi = {
  getMetrics: () => api.get<DashboardMetrics>('/dashboard/metrics/').then((r) => r.data),
};

export const brandsApi = {
  list: () => api.get<PaginatedResponse<Brand>>('/brands/?page_size=100').then((r) => r.data.results),
  create: (data: Partial<Brand>) => api.post<Brand>('/brands/', data).then((r) => r.data),
  update: (id: number, data: Partial<Brand>) => api.put<Brand>(`/brands/${id}/`, data).then((r) => r.data),
  remove: (id: number) => api.delete(`/brands/${id}/`),
};

export const businessesApi = {
  list: (brandId?: number) =>
    api
      .get<PaginatedResponse<Business>>('/businesses/', { params: { page_size: 100, brand: brandId } })
      .then((r) => r.data.results),
  create: (data: Partial<Business>) => api.post<Business>('/businesses/', data).then((r) => r.data),
};

export const reviewsApi = {
  list: (params?: Record<string, string | number>) =>
    api.get<PaginatedResponse<Review>>('/reviews/', { params }).then((r) => r.data),
  importExcel: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return api
      .post<ImportBatch>('/reviews/import/', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
  listBatches: () => api.get<ImportBatch[]>('/reviews/batches/').then((r) => r.data),
};

export const responsesApi = {
  list: (params?: Record<string, string | number>) =>
    api.get<PaginatedResponse<GeneratedResponse>>('/responses/', { params }).then((r) => r.data),
  generateSingle: (payload: Record<string, unknown>) =>
    api.post<GeneratedResponse>('/responses/generate/', payload).then((r) => r.data),
  bulkGenerate: (payload: Record<string, unknown>) =>
    api.post<BulkGenerationJob>('/responses/bulk-generate/', payload).then((r) => r.data),
  listBulkJobs: () => api.get<BulkGenerationJob[]>('/responses/bulk-jobs/').then((r) => r.data),
  regenerate: (id: number, payload?: Record<string, unknown>) =>
    api.post<GeneratedResponse>(`/responses/${id}/regenerate/`, payload || {}).then((r) => r.data),
  edit: (id: number, payload: { generated_response: string; action_by?: string; comments?: string }) =>
    api.put<GeneratedResponse>(`/responses/${id}/edit/`, payload).then((r) => r.data),
  approve: (id: number, payload?: { action_by?: string; comments?: string }) =>
    api.post<GeneratedResponse>(`/responses/${id}/approve/`, payload || {}).then((r) => r.data),
  reject: (id: number, payload?: { action_by?: string; comments?: string }) =>
    api.post<GeneratedResponse>(`/responses/${id}/reject/`, payload || {}).then((r) => r.data),
  markManuallyPublished: (id: number, payload?: { comments?: string }) =>
    api.post<GeneratedResponse>(`/responses/${id}/mark-manually-published/`, payload || {}).then((r) => r.data),
  publish: (id: number) =>
    api.post<{ published: boolean; publishing_status: string; message: string; response: GeneratedResponse }>(
      `/responses/${id}/publish/`
    ).then((r) => r.data),
  history: (params?: Record<string, string | number>) =>
    api.get<PaginatedResponse<ResponseHistoryItem>>('/responses/history/', { params }).then((r) => r.data),
};

export const approvalsApi = {
  pending: (params?: Record<string, string | number>) =>
    api.get<PaginatedResponse<GeneratedResponse>>('/approvals/pending/', { params }).then((r) => r.data),
};

export const uniquenessApi = {
  getConfig: () => api.get<UniquenessConfig>('/uniqueness/config/').then((r) => r.data),
  updateConfig: (data: Partial<UniquenessConfig>) =>
    api.put<UniquenessConfig>('/uniqueness/config/', data).then((r) => r.data),
};

export const exportsApi = {
  downloadUrl: (params?: Record<string, string>) => {
    const search = new URLSearchParams(params || {}).toString();
    return `/api/exports/responses/${search ? `?${search}` : ''}`;
  },
};
