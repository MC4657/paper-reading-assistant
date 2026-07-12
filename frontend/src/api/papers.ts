// 论文 API
import { api } from './client';
import type { Paper } from '../types';

export interface PapersResponse {
  success: boolean;
  papers: Paper[];
  count: number;
}

export interface PaperDetail {
  success: boolean;
  paper_id: string;
  title: string;
  filename: string;
  page_count: number;
  full_text: string;
  highlights: Array<{
    start: number;
    end: number;
    color: string;
    label: string;
    text: string;
    keyword: string;
    page: number;
  }>;
}

export interface UploadResponse {
  success: boolean;
  paper_id: string;
  title: string;
  filename: string;
  page_count: number;
  is_scanned: boolean;
  chunk_count: number;
}

export const papersApi = {
  list: () => api.get<PapersResponse>('/papers'),
  get: (id: string) => api.get<PaperDetail>(`/papers/${id}`),
  upload: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return api.upload<UploadResponse>('/papers/upload', fd);
  },
  delete: (id: string) => api.delete(`/papers/${id}`),
};