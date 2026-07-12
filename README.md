# 论文阅读助手 (Paper Reading Assistant) v3.0

基于 **ReAct Agent** 的学术论文阅读与分析工具，帮助你快速读懂、检索和梳理 PDF 论文。

## ✨ 功能特性

- 📄 **PDF 上传解析**：支持 PyMuPDF / PDFPlumber / Unstructured / PaddleOCR 多引擎解析
- 🔍 **RAG 知识库检索**：ChromaDB 向量库 + BM25 混合检索 + 重排序（Reranker）
- 🤖 **多模型推理**：DeepSeek（DashScope API）与本地 Ollama（Qwen3:8B / Qwen2.5-0.8B）模型路由
- 💡 **智能高亮**：关键论点、方法、实验结论自动标注
- 🕸️ **方法图谱**：以图谱形式呈现论文方法、关系与依赖
- 🧠 **记忆系统**：分层记忆（L1/L2 结构化 + L3 语义命中），控制 Token 预算
- 🛡️ **安全网关**：对模型输出进行安全校验

## 🧱 技术栈

| 层 | 技术 |
| --- | --- |
| 前端 | React 18 + Vite + TypeScript + TailwindCSS + Zustand |
| 后端 | FastAPI + Uvicorn + WebSocket |
| LLM | DeepSeek-V4-Pro (DashScope) / Ollama (Qwen) |
| 向量库 | ChromaDB |
| Embedding | BAAI/bge-large-zh-v1.5 |
| 文档解析 | PyMuPDF + PDFPlumber + Unstructured + PaddleOCR |

## 📁 项目结构

```
paper-reading-assistant/
├── config/             # 全局配置
├── backend/            # FastAPI 后端
│   ├── api/            # 路由层
│   ├── agent/          # LLM 适配 + 模型路由 + ReAct 引擎
│   ├── tools/          # 工具集
│   ├── rag/            # RAG Pipeline
│   ├── parser/         # 文档解析
│   ├── memory/         # 记忆系统
│   ├── safety/         # 安全网关
│   └── domain/         # 领域功能
├── frontend/           # React 前端
├── data/               # 运行时数据（不纳入版本控制）
└── scripts/            # 工具脚本
```

## 🚀 本地运行

### 1. 后端

```bash
# 建议使用虚拟环境
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 配置环境变量（参考 .env.example）
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK / DASHSCOPE 等 API Key

uvicorn backend.main:app --reload --port 8000
```

### 2. 前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开前端提示的本地地址即可使用。

## ⚙️ 配置说明

复制 `.env.example` 为 `.env` 并填写：

- `DEEPSEEK_API_KEY` / DashScope 相关密钥：云端大模型推理
- Ollama 相关配置：本地模型推理（无需联网）

详细规范见 [`AGENTS.md`](./AGENTS.md)。

## 📄 许可证

本项目仅供学习与课程作业使用。
