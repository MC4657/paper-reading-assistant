// 笔记 API
import { api } from './client';
import type { Note } from '../types';

export interface NotesResponse {
  success: boolean;
  notes: Note[];
  count: number;
}

export const notesApi = {
  list: (paperId: string) => api.get<NotesResponse>(`/notes/${paperId}`),
  create: (paperId: string, data: { content: string; page_number?: number; category?: string }) =>
    api.post<{ success: boolean; note: Note }>(`/notes/${paperId}`, data),
  update: (paperId: string, noteId: string, data: { content?: string; category?: string }) =>
    api.put(`/notes/${paperId}/${noteId}`, data),
  delete: (paperId: string, noteId: string) =>
    api.delete(`/notes/${paperId}/${noteId}`),
  exportMd: (paperId: string) => `/api/export/notes/${paperId}?format=md`,
  exportJson: (paperId: string) => `/api/export/notes/${paperId}?format=json`,
};