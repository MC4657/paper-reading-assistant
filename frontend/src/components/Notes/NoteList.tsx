import { useState } from 'react';
import type { Note } from '../../types';
import { Plus, Trash2, FileText, ChevronDown, ChevronUp } from 'lucide-react';

interface NoteListProps {
  notes: Note[];
  currentPage: number;
  onNoteClick: (note: Note) => void;
  onCreateNote: (content: string, pageNum: number) => void;
  onDeleteNote: (noteId: string) => void;
}

export default function NoteList({
  notes, currentPage, onNoteClick, onCreateNote, onDeleteNote,
}: NoteListProps) {
  const [newNote, setNewNote] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const handleCreate = () => {
    if (!newNote.trim()) return;
    onCreateNote(newNote.trim(), currentPage);
    setNewNote('');
    setShowForm(false);
  };

  const handleExpand = (note: Note) => {
    setExpandedId(expandedId === note.id ? null : note.id);
    onNoteClick(note);
  };

  return (
    <div className="flex-1 flex flex-col min-h-0">
      {/* 表单 */}
      {showForm && (
        <div className="p-2 border-b bg-gray-50 dark:bg-gray-750">
          <textarea
            value={newNote}
            onChange={(e) => {
              setNewNote(e.target.value);
              // 自适应高度
              e.target.style.height = 'auto';
              e.target.style.height = e.target.scrollHeight + 'px';
            }}
            placeholder="输入笔记内容（支持多行，自动扩展）..."
            rows={2}
            className="w-full border rounded px-2 py-1.5 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 min-h-[48px]"
          />
          <div className="flex justify-end gap-2 mt-1">
            <button
              onClick={() => { setShowForm(false); setNewNote(''); }}
              className="text-xs text-gray-400 hover:text-gray-600"
            >
              取消
            </button>
            <button
              onClick={handleCreate}
              disabled={!newNote.trim()}
              className="text-xs bg-blue-500 text-white px-2 py-0.5 rounded hover:bg-blue-600 disabled:opacity-50"
            >
              保存
            </button>
          </div>
        </div>
      )}

      {/* 笔记列表 */}
      <div className="flex-1 overflow-auto">
        {notes.length === 0 ? (
          <div className="text-center py-8 text-gray-400 text-sm">
            <FileText size={24} className="mx-auto mb-2 opacity-30" />
            <p>暂无笔记</p>
            <p className="text-xs mt-1">点击下方 + 按钮添加</p>
          </div>
        ) : (
          notes.map((note) => {
            const isExpanded = expandedId === note.id;
            return (
              <div
                key={note.id}
                className="border-b hover:bg-gray-50 dark:hover:bg-gray-700 group"
              >
                <div
                  onClick={() => handleExpand(note)}
                  className="p-2 cursor-pointer"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1 min-w-0">
                      <p className={`text-sm text-gray-700 dark:text-gray-200 ${isExpanded ? '' : 'line-clamp-3'}`}>
                        {note.content}
                      </p>
                      <p className="text-xs text-gray-400 mt-1 flex items-center gap-1">
                        第 {note.page_number} 页 · {note.category || 'general'}
                        {isExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                      </p>
                    </div>
                    <button
                      onClick={(e) => { e.stopPropagation(); onDeleteNote(note.id); }}
                      className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-500 transition-opacity ml-1"
                      title="删除"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* 底部添加按钮 */}
      {!showForm && (
        <div className="border-t p-1.5 shrink-0">
          <button
            onClick={() => setShowForm(true)}
            className="w-full flex items-center justify-center gap-1 py-1 text-xs text-gray-400 hover:text-blue-500 hover:bg-gray-50 dark:hover:bg-gray-700 rounded transition-colors"
          >
            <Plus size={14} /> 添加笔记
          </button>
        </div>
      )}
    </div>
  );
}
