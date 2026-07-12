import { ChevronLeft, ChevronRight, ExternalLink } from 'lucide-react';

interface PDFViewerProps {
  paperId: string;
  pageCount: number;
  currentPage: number;
  onPageChange: (page: number) => void;
}

export default function PDFViewer({
  paperId, pageCount, currentPage, onPageChange,
}: PDFViewerProps) {
  const pdfUrl = `/api/papers/${paperId}/file`;

  return (
    <div className="flex flex-col h-full">
      {/* 工具栏 */}
      <div className="flex items-center justify-between px-3 py-1.5 border-b bg-gray-50 dark:bg-gray-800 shrink-0">
        <div className="flex items-center gap-2">
          <button
            onClick={() => onPageChange(Math.max(1, currentPage - 1))}
            disabled={currentPage <= 1}
            className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded disabled:opacity-30"
            title="上一页"
          >
            <ChevronLeft size={16} />
          </button>
          <span className="text-sm text-gray-600 dark:text-gray-300">
            {currentPage} / {pageCount || '?'}
          </span>
          <button
            onClick={() => onPageChange(Math.min(pageCount, currentPage + 1))}
            disabled={currentPage >= pageCount}
            className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded disabled:opacity-30"
            title="下一页"
          >
            <ChevronRight size={16} />
          </button>
        </div>
        <a
          href={pdfUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="text-xs text-gray-400 hover:text-blue-500 flex items-center gap-1"
          title="在新标签页打开"
        >
          <ExternalLink size={13} />
          新窗口打开
        </a>
      </div>

      {/* PDF 嵌入（使用 embed 更兼容浏览器原生 PDF 查看器） */}
      <div className="flex-1 bg-gray-100 dark:bg-gray-900">
        <embed
          src={`${pdfUrl}#page=${currentPage}`}
          type="application/pdf"
          className="w-full h-full border-0"
        />
      </div>
    </div>
  );
}
