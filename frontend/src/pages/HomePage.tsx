import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAppStore } from '../store/useAppStore';
import { papersApi } from '../api/papers';
import Sidebar from '../components/Layout/Sidebar';
import ChatPanel from '../components/Chat/ChatPanel';

export default function HomePage() {
  const { papers, setPapers, currentPaperId, setCurrentPaper, sidebarOpen } = useAppStore();
  const navigate = useNavigate();

  useEffect(() => {
    papersApi.list().then((res) => {
      if (res.success) setPapers(res.papers);
    }).catch(() => {});
  }, []);

  return (
    <div className="flex h-full">
      {sidebarOpen && <Sidebar />}
      <main className="flex-1 flex flex-col min-w-0">
        <header className="h-12 border-b flex items-center px-4 gap-3 bg-white dark:bg-gray-800">
          <h1 className="font-semibold text-gray-800 dark:text-white">论文阅读助手 v3.0</h1>
          {currentPaperId && (
            <span className="text-sm text-blue-600 bg-blue-50 px-2 py-0.5 rounded">
              当前论文: {papers.find(p => p.paper_id === currentPaperId)?.title || currentPaperId}
            </span>
          )}
        </header>
        <ChatPanel paperId={currentPaperId ?? undefined} />
      </main>
    </div>
  );
}