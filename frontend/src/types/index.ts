// 类型定义

export interface Paper {
  paper_id: string;
  title: string;
  filename: string;
  page_count: number;
}

export interface Note {
  id: string;
  paper_id: string;
  content: string;
  page_number: number;
  highlight_rect?: { x: number; y: number; width: number; height: number };
  category: string;
  created_at: string;
  updated_at: string;
}

export interface Highlight {
  start: number;
  end: number;
  color: string;
  label: string;
  text: string;
  keyword: string;
  page?: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  events?: ChatEvent[];
}

export interface ChatEvent {
  type: 'thought' | 'action' | 'observation' | 'answer' | 'error' | 'ready';
  content: string;
  tool_name?: string;
  tool_input?: Record<string, unknown>;
}

export interface GraphData {
  nodes: Array<{
    id: string;
    label: string;
    type: string;
    size: number;
  }>;
  edges: Array<{
    source: string;
    target: string;
    relation: string;
  }>;
}

export interface ReadingGuideData {
  title: string;
  sections: Array<{
    level: number;
    title: string;
    start: number;
    word_count: number;
  }>;
  reading_time: {
    total_minutes: number;
    cn_chars: number;
    en_words: number;
  };
  total_pages: number;
}

export interface SearchResult {
  title: string;
  summary: string;
  url: string;
  published: string;
  authors: string[];
}

export type ModelType = 'deepseek-v4-pro' | 'qwen3:8b' | 'qwen2.5:0.8b'