"""
FastAPI 入口 — CORS + 路由注册 + 启动事件
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import (
    BACKEND_HOST, BACKEND_PORT, LOG_LEVEL, LOG_DIR, DEEPSEEK_API_KEY
)

# 配置日志
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "backend.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
    force=True,
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("=" * 50)
    logger.info("论文阅读助手 v3.0 启动中...")
    logger.info(f"API Key 已配置: {'是' if DEEPSEEK_API_KEY else '否'}")
    logger.info(f"日志目录: {LOG_DIR}")

    # 注册全部工具
    from backend.tools.init_tools import register_all_tools
    registry = register_all_tools()
    logger.info(f"已注册工具: {registry.get_tool_names()}")

    yield
    logger.info("论文阅读助手 v3.0 关闭")


app = FastAPI(
    title="论文阅读助手 v3.0",
    description="基于 ReAct Agent 的学术论文阅读与分析工具",
    version="3.0.0",
    lifespan=lifespan,
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """根路径 → 重定向到 API 文档"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")


@app.get("/api/health")
async def health_check():
    """健康检查端点"""
    return {
        "status": "ok",
        "version": "3.0.0",
        "models": {
            "default": "deepseek-chat",
            "fallback": "qwen3:8b",
            "light": "qwen2.5:0.8b",
        },
    }


# 注册 API 路由
from backend.api.chat import router as chat_router
from backend.api.papers import router as papers_router
from backend.api.notes import router as notes_router
from backend.api.search import router as search_router
from backend.api.export import router as export_router

app.include_router(chat_router)
app.include_router(papers_router)
app.include_router(notes_router)
app.include_router(search_router)
app.include_router(export_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=BACKEND_HOST,
        port=BACKEND_PORT,
        reload=False,
        log_level=LOG_LEVEL.lower(),
    )