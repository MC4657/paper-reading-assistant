// Zustand 全局状态管理
import { create } from 'zustand';
import type { Paper, ChatMessage, ChatEvent, ModelType } from '../types';

interface AppState {
  // 论文
  papers: Paper[];
  currentPaperId: string | null;
  previousPaperId: string | null;
  paperHistory: string[];  // 最近阅读的论文ID历史列表
  setPapers: (papers: Paper[]) => void;
  addPaper: (paper: Paper) => void;
  removePaper: (id: string) => void;
  setCurrentPaper: (id: string | null) => void;

  // 对话
  messages: ChatMessage[];
  isStreaming: boolean;
  currentEvents: ChatEvent[];
  addMessage: (msg: ChatMessage) => void;
  updateLastMessage: (content: string, events?: ChatEvent[]) => void;
  setIsStreaming: (v: boolean) => void;
  setCurrentEvents: (events: ChatEvent[]) => void;
  addEvent: (event: ChatEvent) => void;
  clearMessages: () => void;

  // 模型
  model: ModelType;
  setModel: (model: ModelType) => void;

  // UI
  sidebarOpen: boolean;
  toggleSidebar: () => void;
  setSidebarOpen: (v: boolean) => void;
}

export const useAppStore = create<AppState>((set) => ({
  papers: [],
  currentPaperId: null,
  previousPaperId: null,
  paperHistory: [],
  setPapers: (papers) => set({ papers }),
  addPaper: (paper) => set((s) => ({ papers: [...s.papers, paper] })),
  removePaper: (id) => set((s) => ({ papers: s.papers.filter((p) => p.paper_id !== id) })),
  setCurrentPaper: (id) =>
    set((s) => {
      // 当前论文变为"上一篇"，新论文变为当前
      const prev = s.currentPaperId;
      const history = prev && prev !== id && !s.paperHistory.includes(prev)
        ? [prev, ...s.paperHistory].slice(0, 10)
        : s.paperHistory;
      return {
        currentPaperId: id,
        previousPaperId: prev && prev !== id ? prev : s.previousPaperId,
        paperHistory: history,
      };
    }),

  messages: [],
  isStreaming: false,
  currentEvents: [],
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  updateLastMessage: (content, events) =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length > 0) {
        msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], content, events };
      }
      return { messages: msgs };
    }),
  setIsStreaming: (v) => set({ isStreaming: v }),
  setCurrentEvents: (events) => set({ currentEvents: events }),
  addEvent: (event) => set((s) => ({ currentEvents: [...s.currentEvents, event] })),
  clearMessages: () => set({ messages: [], currentEvents: [] }),

  model: 'deepseek-chat',
  setModel: (model) => set({ model }),

  sidebarOpen: true,
  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  setSidebarOpen: (v) => set({ sidebarOpen: v }),
}));
