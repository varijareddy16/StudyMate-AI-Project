/**
 * Central API client — all backend calls go through this module.
 * Automatically attaches the Bearer token from localStorage and handles
 * token refresh when the access token expires.
 */

import axios from 'axios';
import type { AxiosInstance } from 'axios';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

// ── Token refresh state ───────────────────────────────────────────────────────
let isRefreshing = false;
let refreshSubscribers: ((token: string) => void)[] = [];

function onRefreshed(token: string) {
  refreshSubscribers.forEach((cb) => cb(token));
  refreshSubscribers = [];
}

function addRefreshSubscriber(cb: (token: string) => void) {
  refreshSubscribers.push(cb);
}

// ── Request interceptor — attach token ───────────────────────────────────────
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// ── Response interceptor — handle 401 with refresh ───────────────────────────
apiClient.interceptors.response.use(
  (res) => res,
  async (err) => {
    const originalRequest = err.config;

    // Only handle 401 on protected routes (not auth routes themselves)
    if (
      err.response?.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url?.includes('/auth/login') &&
      !originalRequest.url?.includes('/auth/signup')
    ) {
      const refreshToken = localStorage.getItem('refresh_token');

      // No refresh token — clear session and redirect
      if (!refreshToken) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
        window.location.href = '/login';
        return Promise.reject(err);
      }

      // Already refreshing — queue this request
      if (isRefreshing) {
        return new Promise((resolve) => {
          addRefreshSubscriber((newToken: string) => {
            originalRequest.headers.Authorization = `Bearer ${newToken}`;
            resolve(apiClient(originalRequest));
          });
        });
      }

      // Start refresh
      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const res = await axios.post(`${BASE_URL}/auth/refresh`, {
          refresh_token: refreshToken,
        });
        const { access_token, refresh_token: newRefresh } = res.data;

        localStorage.setItem('access_token', access_token);
        if (newRefresh) localStorage.setItem('refresh_token', newRefresh);

        apiClient.defaults.headers.common.Authorization = `Bearer ${access_token}`;
        onRefreshed(access_token);

        originalRequest.headers.Authorization = `Bearer ${access_token}`;
        return apiClient(originalRequest);
      } catch {
        // Refresh failed — session truly expired
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        localStorage.removeItem('user');
        window.location.href = '/login';
        return Promise.reject(err);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(err);
  }
);

// ─── Auth ─────────────────────────────────────────────────────────────────────

export const authApi = {
  signup: (email: string, password: string, fullName: string) =>
    apiClient.post('/auth/signup', { email, password, full_name: fullName }),

  login: (email: string, password: string) =>
    apiClient.post('/auth/login', { email, password }),

  me: () => apiClient.get('/auth/me'),
};

// ─── PDF / Documents ──────────────────────────────────────────────────────────

export const pdfApi = {
  upload: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return apiClient.post('/pdf/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },

  listDocuments: () => apiClient.get('/pdf/documents'),

  deleteDocument: (id: string) => apiClient.delete(`/pdf/documents/${id}`),
};

// ─── Planner ──────────────────────────────────────────────────────────────────

export const plannerApi = {
  createTask: (payload: {
    natural_language?: string;
    task?: string;
    subject?: string;
    description?: string;
    due_date?: string;
    priority?: string;
  }) => apiClient.post('/planner/tasks', payload),

  listTasks: (params?: { completed?: boolean; subject?: string; priority?: string }) =>
    apiClient.get('/planner/tasks', { params }),

  updateTask: (id: string, updates: Record<string, unknown>) =>
    apiClient.patch(`/planner/tasks/${id}`, updates),

  deleteTask: (id: string) => apiClient.delete(`/planner/tasks/${id}`),
};

// ─── Study ────────────────────────────────────────────────────────────────────

export const studyApi = {
  generateQuiz: (payload: {
    subject: string;
    topic?: string;
    document_id?: string;
    num_questions?: number;
  }) => apiClient.post('/study/generate-quiz', payload),

  generateFlashcards: (payload: {
    subject: string;
    topic?: string;
    document_id?: string;
    num_cards?: number;
  }) => apiClient.post('/study/generate-flashcards', payload),

  saveQuizResult: (payload: {
    subject: string;
    topic?: string;
    score: number;
    total_questions: number;
    correct_questions: number;
  }) => apiClient.post('/study/save-quiz-result', payload),

  getDashboard: () => apiClient.get('/study/dashboard'),

  logSession: (payload: { subject?: string; duration_minutes: number }) =>
    apiClient.post('/study/log-session', payload),
};

// ─── Q&A ──────────────────────────────────────────────────────────────────────

export const qaApi = {
  ask: (payload: { question: string; document_id?: string; use_web?: boolean }) =>
    apiClient.post('/qa/ask', payload),
};

// ─── Browser ──────────────────────────────────────────────────────────────────

export const browserApi = {
  search: (query: string) => apiClient.post('/browser/search', { query }),
};

// ─── Chat ─────────────────────────────────────────────────────────────────────

export const chatApi = {
  send: (message: string) => apiClient.post('/chat', { message }),
};

// ─── Notifications ────────────────────────────────────────────────────────────

export const notificationsApi = {
  list: (unreadOnly = false) =>
    apiClient.get('/notifications', { params: { unread_only: unreadOnly } }),

  markRead: (id: string) => apiClient.patch(`/notifications/${id}/read`),

  markAllRead: () => apiClient.post('/notifications/read-all'),
};

// ─── Health ───────────────────────────────────────────────────────────────────

export const healthApi = {
  check: () => apiClient.get('/health'),
};
