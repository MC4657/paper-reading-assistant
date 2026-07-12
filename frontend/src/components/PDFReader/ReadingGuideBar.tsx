import { useEffect, useState } from 'react';
import { papersApi } from '../../api/papers';
import type { ReadingGuideData } from '../../types';
import { Clock, BookOpen } from 'lucide-react';

interface ReadingGuideBarProps {
  paperId: string;
  currentPage: number;
}

export default function ReadingGuideBar({ paperId, currentPage }: ReadingGuideBarProps) {
  const [guide, setGuide] = useState<ReadingGuideData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    papersApi.get(paperId)
      .then((data) => {
        if (data.full_text) {
          // 简单估算阅读向导
          const sections = data.full_text
            .split('\n')
            .filter((line) => /^(Abstract|Introduction|Related|Method|Experiment|Result|Conclusion|Discussion|Reference)/i.test(line.trim()))
            .map((title, i) => ({
              level: 1,
              title: title.trim().slice(0, 50),
              start: i,
              word_count: 500,
            }));
          const cnChars = (data.full_text.match(/[\u4e00-\u9fff]/g) || []).length;
          const enWords = (data.full_text.match(/[a-zA-Z]+/g) || []).length;
          setGuide({
            title: data.title,
            sections,
            reading_time: {
              total_minutes: Math.max(1, Math.round(cnChars / 300 + enWords / 250)),
              cn_chars: cnChars,
              en_words: enWords,
            },
            total_pages: data.page_count,
          });
        }
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, [paperId]);

  if (loading || !guide) return null;

  const progress = Math.round((currentPage / guide.total_pages) * 100);

  return (
    <div className="border-t bg-gray-50 dark:bg-gray-800 px-3 py-1.5 shrink-0">
      <div className="flex items-center gap-4 text-xs text-gray-500">
        <div className="flex items-center gap-1">
          <Clock size={12} />
          <span>预计 {guide.reading_time.total_minutes} 分钟</span>
        </div>
        <div className="flex items-center gap-1">
          <BookOpen size={12} />
          <span>{guide.total_pages} 页</span>
        </div>
        <div className="flex-1 flex items-center gap-2">
          <div className="flex-1 h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-500 rounded-full transition-all duration-300"
              style={{ width: `${progress}%` }}
            />
          </div>
          <span className="w-8 text-right">{progress}%</span>
        </div>
      </div>
    </div>
  );
}