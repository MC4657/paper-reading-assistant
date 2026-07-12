// WebSocket 聊天客户端
import type { ChatEvent } from '../types';

export function createChatSocket(model?: string): WebSocket {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = window.location.host;
  const params = model ? `?model=${model}` : '';
  return new WebSocket(`${protocol}//${host}/api/chat${params}`);
}

export function sendMessage(
  ws: WebSocket,
  message: string,
  model?: string,
  paperId?: string,
  previousPaperId?: string,
) {
  ws.send(JSON.stringify({
    message,
    model,
    paper_id: paperId,
    previous_paper_id: previousPaperId,
  }));
}

export function parseEvent(data: string): ChatEvent {
  return JSON.parse(data);
}
