import { useState } from 'react';
import type { ChatEvent } from '../../types';
import { Brain, Wrench, Eye, ChevronDown, ChevronRight } from 'lucide-react';

interface ThoughtChainProps {
  events: ChatEvent[];
  collapsed?: boolean;
}

const TYPE_ICONS: Record<string, React.ReactNode> = {
  thought: <Brain size={12} />,
  action: <Wrench size={12} />,
  observation: <Eye size={12} />,
};

const TYPE_COLORS: Record<string, string> = {
  thought: 'text-purple-500 bg-purple-50 dark:bg-purple-900/30',
  action: 'text-orange-500 bg-orange-50 dark:bg-orange-900/30',
  observation: 'text-green-500 bg-green-50 dark:bg-green-900/30',
  answer: 'text-blue-500 bg-blue-50 dark:bg-blue-900/30',
  error: 'text-red-500 bg-red-50 dark:bg-red-900/30',
};

const TYPE_LABELS: Record<string, string> = {
  thought: '思考',
  action: '行动',
  observation: '观察',
  answer: '回答',
  error: '错误',
};

export default function ThoughtChain({ events, collapsed: defaultCollapsed = false }: ThoughtChainProps) {
  const [collapsed, setCollapsed] = useState(defaultCollapsed);

  const visibleEvents = events.filter(
    (e) => ['thought', 'action', 'observation'].includes(e.type)
  );

  if (visibleEvents.length === 0) return null;

  return (
    <div className="mt-2 text-xs">
      <button
        onClick={() => setCollapsed(!collapsed)}
        className="flex items-center gap-1 text-gray-400 hover:text-gray-600 mb-1"
      >
        {collapsed ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
        思考链 ({visibleEvents.length} 步)
      </button>
      {!collapsed && (
        <div className="space-y-1 pl-4 border-l-2 border-gray-200 dark:border-gray-600">
          {visibleEvents.map((evt, i) => (
            <div
              key={i}
              className={`flex items-start gap-1.5 px-2 py-1 rounded ${TYPE_COLORS[evt.type] || 'text-gray-500'}`}
            >
              <span className="mt-0.5">{TYPE_ICONS[evt.type]}</span>
              <div>
                <span className="font-medium">{TYPE_LABELS[evt.type] || evt.type}</span>
                <span className="text-gray-500 ml-1">{evt.content.slice(0, 100)}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}