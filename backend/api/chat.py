"""
WebSocket 流式对话 API
"""
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query

from backend.agent.react_engine import react_engine
from backend.agent.model_router import model_router
from backend.memory.sliding_window import sliding_window
from backend.safety.safety_gate import safety_gate
from config.roles import Role

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/api/chat")
async def chat_websocket(
    websocket: WebSocket,
    role: str = Query("user", description="用户角色"),
):
    """WebSocket 流式对话端点"""
    await websocket.accept()
    logger.info(f"WebSocket 连接已建立，角色: {role}")

    # 解析角色
    try:
        user_role = Role(role)
    except ValueError:
        user_role = Role.USER

    # 发送就绪事件
    await websocket.send_json({
        "type": "ready",
        "content": "论文阅读助手已就绪",
        "role": user_role.value,
    })

    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            message = json.loads(data)
            user_message = message.get("message", "").strip()
            model_override = message.get("model", None)
            paper_id = message.get("paper_id", None)
            previous_paper_id = message.get("previous_paper_id", None)

            # 安全检测
            sanitized, error = safety_gate.sanitize_input(user_message)
            if error:
                await websocket.send_json({
                    "type": "error",
                    "content": error,
                    "tool_name": None,
                    "tool_input": None,
                })
                continue

            # 保存到记忆
            sliding_window.add("user", sanitized)

            # 模型路由
            model = model_override or model_router.route(sanitized)

            # 执行 ReAct 循环
            try:
                async for event in react_engine.run(
                    user_message=sanitized,
                    role=user_role,
                    model=model,
                    paper_id=paper_id,
                    previous_paper_id=previous_paper_id,
                ):
                    await websocket.send_json(event)

                    # 保存助手回答到记忆
                    if event["type"] == "answer":
                        sliding_window.add("assistant", event["content"])

            except Exception as e:
                logger.error(f"ReAct 执行失败: {e}")
                await websocket.send_json({
                    "type": "error",
                    "content": f"处理请求时出错: {e}",
                    "tool_name": None,
                    "tool_input": None,
                })

    except WebSocketDisconnect:
        logger.info("WebSocket 连接已断开")
    except Exception as e:
        logger.error(f"WebSocket 异常: {e}")