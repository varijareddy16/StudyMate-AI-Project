// ─── Auth ───────────────────────────────────────────────────────────────────

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

// ─── Planner ────────────────────────────────────────────────────────────────

export type Priority = 'low' | 'medium' | 'high';

export interface Task {
  id: string;
  user_id: string;
  task: string;
  subject?: string;
  description?: string;
  due_date?: string;
  priority: Priority;
  completed: boolean;
  created_at: string;
  updated_at: string;
}

// ─── Documents ──────────────────────────────────────────────────────────────

export interface Document {
  id: string;
  filename: string;
  file_size: number;
  page_count?: number;
  uploaded_at: string;
}

// ─── Study ──────────────────────────────────────────────────────────────────

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_answer: string;
  explanation: string;
}

export interface Quiz {
  questions: QuizQuestion[];
  subject: string;
  topic?: string;
  grounded: boolean;
  message?: string;
}

export interface Flashcard {
  front: string;
  back: string;
  hint?: string;
}

export interface DashboardData {
  subjects: SubjectProgress[];
  weak_topics: WeakTopic[];
  quiz_performance: number;
  study_streak: number;
  daily_learning_time: number;
  today_goal: number;
  total_quizzes: number;
}

export interface SubjectProgress {
  id: string;
  subject: string;
  hours_studied: number;
  completion_pct: number;
  last_studied_at?: string;
}

export interface WeakTopic {
  topic: string;
  avg_score: number;
}

// ─── Notifications ──────────────────────────────────────────────────────────

export interface Notification {
  id: string;
  message: string;
  type: 'deadline' | 'missed_session' | 'reminder' | 'general';
  is_read: boolean;
  created_at: string;
  ref_id?: string;
}

// ─── Chat ───────────────────────────────────────────────────────────────────

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  agents_used?: string[];
}

export interface ChatResponse {
  response: string;
  agents_used: string[];
  confidence: number;
}

// ─── Browser ────────────────────────────────────────────────────────────────

export interface SearchResult {
  url: string;
  title: string;
  snippet: string;
  content?: string;
}

export interface BrowserResponse {
  success: boolean;
  data?: {
    type: 'search' | 'scrape';
    query?: string;
    url?: string;
    results?: SearchResult[];
    content?: string;
  };
  error?: string;
}

// ─── Q&A ────────────────────────────────────────────────────────────────────

export interface QASource {
  type: 'pdf' | 'web';
  text: string;
  url?: string;
}

export interface QAResponse {
  answer: string;
  sources: QASource[];
  has_context: boolean;
}
