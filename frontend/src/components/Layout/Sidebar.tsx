import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAppStore } from '../../store/useAppStore';
import { papersApi } from '../../api/papers';
import type { Paper, ModelType } from '../../types';
import { BookOpen, Upload, Trash2, Search, Settings, PanelLeftClose } from 'lucide-react';

const MODEL_OPTIONS: { value: ModelType; label: string }[] = [
  { value: 'deepseek-chat', label: 'DeepSeek Chat' },
  { value: 'qwen3:8b', label: 'Qwen3 8B' },
  { value: 'qwen2.5:0.8b', label: 'Qwen2.5 0.8B' },
];

export default function Sidebar() {
  const navigate = useNavigate();
  const {
    papers, setPapers, addPaper, removePaper,
    currentPaperId, setCurrentPaper,
    model, setModel, clearMessages, setSidebarOpen,
  } = useAppStore();
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const res = await papersApi.upload(file);
      if (res.success) {
        addPaper({
          paper_id: res.paper_id,
          title: res.title,
          filename: res.filename,
          page_count: res.page_count,
        });
        setCurrentPaper(res.paper_id);
      }
    } catch (err: any) {
      alert('上传失败: ' + err.message);
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const handleDelete = async (paper: Paper) => {
    if (!confirm(`确定删除「${paper.title}」？`)) return;
    try {
      await papersApi.delete(paper.paper_id);
      removePaper(paper.paper_id);
      if (currentPaperId === paper.paper_id) setCurrentPaper(null);
    } catch (err: any) {
      alert('删除失败: ' + err.message);
    }
  };

  const handleSelectPaper = (paper: Paper) => {
    setCurrentPaper(paper.paper_id);
    navigate(`/read/${paper.paper_id}`);
  };

  return (
    <aside className="w-[280px] border-r bg-white dark:bg-gray-800 flex flex-col shrink-0">
      {/* 头部 */}
      <div className="h-12 border-b flex items-center justify-between px-3">
        <div className="flex items-center gap-2">
          <BookOpen size={18} className="text-blue-500" />
          <span className="font-semibold text-sm">论文库</span>
        </div>
        <button
          onClick={() => setSidebarOpen(false)}
          className="text-gray-400 hover:text-gray-600"
          title="收起侧边栏"
        >
          <PanelLeftClose size={16} />
        </button>
      </div>

      {/* 论文列表 */}
      <div className="flex-1 overflow-auto p-2">
        <div className="text-xs text-gray-400 mb-2 px-1">
          {papers.length === 0 ? '暂无论文，请上传 PDF' : `共 ${papers.length} 篇论文`}
        </div>

        {papers.length === 0 && (
          <div className="text-center py-8 text-gray-400 text-sm">
            <BookOpen size={32} className="mx-auto mb-2 opacity-30" />
            <p>点击下方按钮上传论文</p>
          </div>
        )}

        {papers.map((paper) => (
          <div
            key={paper.paper_id}
            onClick={() => handleSelectPaper(paper)}
            className={`p-2 mb-1 rounded cursor-pointer group transition-colors ${
              currentPaperId === paper.paper_id
                ? 'bg-blue-50 dark:bg-blue-900/30 border border-blue-200'
                : 'hover:bg-gray-50 dark:hover:bg-gray-700 border border-transparent'
            }`}
          >
            <div className="flex items-start justify-between">
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-gray-700 dark:text-gray-200 truncate">
                  {paper.title}
                </p>
                <p className="text-xs text-gray-400 mt-0.5">
                  {paper.filename} · {paper.page_count}页
                </p>
              </div>
              <button
                onClick={(e) => { e.stopPropagation(); handleDelete(paper); }}
                className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-500 transition-opacity ml-1"
                title="删除"
              >
                <Trash2 size={14} />
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* 底部 */}
      <div className="border-t p-2 space-y-2">
        {/* 上传按钮 */}
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,.doc"
          onChange={handleUpload}
          className="hidden"
        />
        <button
          onClick={() => fileRef.current?.click()}
          disabled={uploading}
          className="w-full flex items-center justify-center gap-2 py-1.5 bg-blue-500 text-white rounded text-sm hover:bg-blue-600 disabled:opacity-50 transition-colors"
        >
          <Upload size={14} />
          {uploading ? '上传中...' : '上传论文'}
        </button>

        {/* 模型选择 */}
        <div className="flex items-center gap-2 text-xs">
          <Settings size={12} className="text-gray-400" />
          <select
            value={model}
            onChange={(e) => setModel(e.target.value as ModelType)}
            className="flex-1 bg-gray-50 dark:bg-gray-700 border rounded px-1 py-0.5 text-gray-600 dark:text-gray-300 text-xs"
          >
            {MODEL_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
        </div>
      </div>
    </aside>
  );
}