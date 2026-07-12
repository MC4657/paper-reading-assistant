import { useState, useRef, useEffect, useCallback } from 'react';
import { useAppStore } from '../../store/useAppStore';
import { createChatSocket, sendMessage, parseEvent } from '../../api/chat';
import type { ChatMessage, ChatEvent } from '../../types';
import ChatInput from './ChatInput';
import ThoughtChain from './ThoughtChain';
import { Bot, User } from 'lucide-react';

interface ChatPanelProps {
  compact?: boolean;
  paperId?: string;
}

export default function ChatPanel({ compact = false, paperId }: ChatPanelProps) {
  const {
    messages, addMessage, updateLastMessage,
    isStreaming, setIsStreaming,
    currentEvents, setCurrentEvents, addEvent,
    model, clearMessages, previousPaperId,
  } = useAppStore();
  const [input, setInput] = useState('');
  const wsRef = useRef<WebSocket | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const eventsRef = useRef<ChatEvent[]>([]);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentEvents]);

  const getOrCreateSocket = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      return wsRef.current;
    }
    const ws = createChatSocket(model);
    wsRef.current = ws;
    return ws;
  }, [model]);

  const handleSend = useCallback(() => {
    const text = input.trim();
    if (!text || isStreaming) return;
    setInput('');

    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: text,
      timestamp: new Date().toISOString(),
    };
    addMessage(userMsg);
    setCurrentEvents([]);
    eventsRef.current = [];

    const assistantMsg: ChatMessage = {
      id: (Date.now() + 1).toString(),
      role: 'assistant',
      content: '',
      timestamp: new Date().toISOString(),
      events: [],
    };
    addMessage(assistantMsg);
    setIsStreaming(true);

    const ws = getOrCreateSocket();

    let fullContent = '';

    ws.onopen = () => {
      sendMessage(ws, text, model, paperId, previousPaperId ?? undefined);
    };

    ws.onmessage = (event) => {
      const evt = parseEvent(event.data);
      addEvent(evt);
      eventsRef.current.push(evt);

      if (evt.type === 'answer') {
        fullContent += evt.content;
        updateLastMessage(fullContent, [...eventsRef.current]);
        setIsStreaming(false);
      } else if (evt.type === 'error') {
        fullContent = evt.content;
        updateLastMessage(fullContent, [...eventsRef.current]);
        setIsStreaming(false);
      } else if (evt.type === 'thought' || evt.type === 'action' || evt.type === 'observation') {
        const updatedEvents = [...eventsRef.current];
        setCurrentEvents(updatedEvents);
        updateLastMessage(fullContent, updatedEvents);
      }
    };

    ws.onclose = () => {
      wsRef.current = null;
      if (isStreaming) {
        setIsStreaming(false);
      }
    };

    ws.onerror = () => {
      wsRef.current = null;
      setIsStreaming(false);
      updateLastMessage('连接失败，请检查后端是否运行', []);
    };

    if (ws.readyState === WebSocket.OPEN) {
      sendMessage(ws, text, model, paperId, previousPaperId ?? undefined);
    }
  }, [input, isStreaming, model, paperId, previousPaperId, getOrCreateSocket]);

  // Empty state
  if (messages.length === 0) {
    return (
      <div className="flex-1 flex flex-col">
        <div className="flex-1 flex items-center justify-center text-gray-400 text-sm">
          <div className="text-center">
            <Bot size={40} className="mx-auto mb-3 opacity-30" />
            <p>上传论文后开始对话</p>
            <p className="text-xs mt-1">可以提问论文内容、总结、方法对比等</p>
          </div>
        </div>
        <div className="p-3 border-t">
          <ChatInput
            value={input}
            onChange={setInput}
            onSend={handleSend}
            disabled={isStreaming}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col min-h-0">
      <div ref={containerRef} className="flex-1 overflow-auto p-3 space-y-3">
        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}

        {/* 思考链展示 */}
        {isStreaming && currentEvents.length > 0 && (
          <ThoughtChain events={currentEvents} />
        )}

        {isStreaming && (
          <div className="flex items-center gap-2 text-gray-400 text-sm">
            <div className="animate-spin w-3 h-3 border border-blue-500 border-t-transparent rounded-full" />
            思考中...
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>
      <div className="p-3 border-t">
        <ChatInput
          value={input}
          onChange={setInput}
          onSend={handleSend}
          disabled={isStreaming}
        />
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === 'user';

  return (
    <div className={`flex gap-2 ${isUser ? 'justify-end' : 'justify-start'}`}>
      {!isUser && (
        <div className="w-6 h-6 rounded-full bg-blue-100 dark:bg-blue-900 flex items-center justify-center shrink-0">
          <Bot size={14} className="text-blue-500" />
        </div>
      )}
      <div
        className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${
          isUser
            ? 'bg-blue-500 text-white'
            : 'bg-gray-100 dark:bg-gray-700 text-gray-800 dark:text-gray-200'
        }`}
      >
        <div className="whitespace-pre-wrap break-words">{message.content}</div>
        {message.events && message.events.length > 0 && (
          <ThoughtChain events={message.events} collapsed />
        )}
      </div>
      {isUser && (
        <div className="w-6 h-6 rounded-full bg-gray-300 dark:bg-gray-600 flex items-center justify-center shrink-0">
          <User size={14} className="text-white" />
        </div>
      )}
    </div>
  );
}
