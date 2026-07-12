# AGENTS.md — 论文阅读助手 v3.0

## 项目概述
论文阅读助手是一个基于 ReAct Agent 的学术论文阅读与分析工具，支持 PDF 上传解析、RAG 知识库检索、多模型推理、智能高亮、方法图谱等功能。

## 技术栈
- 前端: React 18 + Vite + TypeScript + TailwindCSS + Zustand
- 后端: FastAPI + Uvicorn + WebSocket
- LLM: DeepSeek-V4-Pro (DashScope API) + Ollama (Qwen3:8B / Qwen2.5-0.8B)
- 向量数据库: ChromaDB
- Embedding: BAAI/bge-large-zh-v1.5
- 文档解析: PyMuPDF + PDFPlumber + Unstructured + PaddleOCR

## 项目结构
```
paper-reading-assistant/
├── config/             # 全局配置
├── backend/            # FastAPI 后端
│   ├── api/            # 路由层
│   ├── agent/          # LLM适配 + 模型路由 + ReAct引擎
│   ├── tools/          # 10种工具
│   ├── rag/            # RAG Pipeline
│   ├── parser/         # 文档解析
│   ├── memory/         # 记忆系统
│   ├── safety/         # 安全网关
│   └── domain/         # 领域功能
├── frontend/           # React 前端
├── data/               # 运行时数据
└── scripts/            # 工具脚本
```

## AI 协作规范
- 使用中文注释和文档
- 遵循 PEP 8 代码风格
- 每步开发完成后立即验证
- 错误处理使用 try/except + 日志记录
- 配置使用环境变量 + config/settings.py
- 所有 API 路由使用 FastAPI 依赖注入