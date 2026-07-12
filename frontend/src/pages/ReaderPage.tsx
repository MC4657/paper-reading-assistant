import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAppStore } from '../store/useAppStore';
import { papersApi, PaperDetail } from '../api/papers';
import { notesApi } from '../api/notes';
import type { Note } from '../types';
import PDFViewer from '../components/PDFReader/PDFViewer';
import ReadingGuideBar from '../components/PDFReader/ReadingGuideBar';
import ChatPanel from '../components/Chat/ChatPanel';
import NoteList from '../components/Notes/NoteList';
import { MessageSquare, StickyNote, Download } from 'lucide-react';

export default function ReaderPage() {
  const { paperId } = useParams<{ paperId: string }>();
  const navigate = useNavigate();
  const { setCurrentPaper } = useAppStore();
  const [paper, setPaper] = useState<PaperDetail | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [currentPage, setCurrentPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!paperId) return;
    setCurrentPaper(paperId);
    setLoading(true);
    setError(null);
    setNotes([]);

    papersApi.get(paperId)
      .then((data) => {
        setPaper(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });

    notesApi.list(paperId)
      .then((res) => {
        if (res.success) setNotes(res.notes);
      })
      .catch(() => {
        setNotes([]);
      });
  }, [paperId]);

  const handleNoteClick = (note: Note) => {
    setCurrentPage(note.page_number);
  };

  const handleCreateNote = async (content: string, pageNum: number) => {
    if (!paperId) return;
    try {
      const res = await notesApi.create(paperId, { content, page_number: pageNum });
      if (res.success) setNotes((prev) => [...prev, res.note]);
    } catch {}
  };

  const handleDeleteNote = async (noteId: string) => {
    if (!paperId) return;
    try {
      await notesApi.delete(paperId, noteId);
      setNotes((prev) => prev.filter((n) => n.id !== noteId));
    } catch {}
  };

  if (loading) {
    return (
      <div className="h-full flex items-center justify-center bg-white dark:bg-gray-900">
        <div className="text-center">
          <div className="animate-spin w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full mx-auto mb-3" />
          <p className="text-gray-500">加载论文中...</p>
        </div>
      </div>
    );
  }

  if (error || !paper) {
    return (
      <div className="h-full flex items-center justify-center bg-white dark:bg-gray-900">
        <div className="text-center">
          <p className="text-red-500 mb-3">{error || '论文不存在'}</p>
          <button onClick={() => navigate('/')} className="text-blue-500 hover:underline text-sm">
            返回首页
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col bg-white dark:bg-gray-900">
      {/* 顶部工具栏 */}
      <header className="h-12 border-b flex items-center justify-between px-4 bg-white dark:bg-gray-800 shrink-0">
        <div className="flex items-center gap-3">
          <button onClick={() => navigate('/')} className="text-gray-500 hover:text-gray-700">
            &larr; 返回
          </button>
          <h2 className="font-medium text-sm text-gray-700 dark:text-gray-200 truncate max-w-md">
            {paper.title}
          </h2>
        </div>
        <div className="flex items-center gap-1">
          <a
            href={notesApi.exportMd(paperId!)}
            className="px-2 py-1 text-xs text-gray-500 hover:text-gray-700 flex items-center gap-1"
            download
          >
            <Download size={14} /> 导出笔记
          </a>
        </div>
      </header>

      {/* 主内容区：PDF左50% + 对话/笔记右50% */}
      <div className="flex-1 flex min-h-0">
        {/* PDF 阅读区 — 50% */}
        <div className="flex-1 flex flex-col min-w-0 border-r border-gray-200 dark:border-gray-700">
          <div className="flex-1 overflow-hidden">
            <PDFViewer
              paperId={paperId!}
              pageCount={paper.page_count}
              currentPage={currentPage}
              onPageChange={setCurrentPage}
            />
          </div>
          <ReadingGuideBar paperId={paperId!} currentPage={currentPage} />
        </div>

        {/* 右侧面板 — 50%：对话（左）+ 笔记（右）对等 */}
        <div className="flex-1 flex flex-row min-w-0 bg-white dark:bg-gray-800">
          {/* 对话 — 右半的 50% */}
          <div className="flex-1 flex flex-col min-w-0 border-r border-gray-200 dark:border-gray-700">
            <div className="px-3 py-1.5 border-b bg-gray-50 dark:bg-gray-750 text-xs font-medium text-gray-500 flex items-center gap-1.5 shrink-0">
              <MessageSquare size={13} /> 对话
            </div>
            <ChatPanel compact paperId={paperId!} />
          </div>

          {/* 笔记 — 右半的 50% */}
          <div className="flex-1 flex flex-col min-w-0">
            <div className="px-3 py-1.5 border-b bg-gray-50 dark:bg-gray-750 text-xs font-medium text-gray-500 flex items-center gap-1.5 shrink-0">
              <StickyNote size={13} /> 笔记 ({notes.length})
            </div>
            <NoteList
              notes={notes}
              currentPage={currentPage}
              onNoteClick={handleNoteClick}
              onCreateNote={handleCreateNote}
              onDeleteNote={handleDeleteNote}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
