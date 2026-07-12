"""
全局配置模块 — 统一管理环境变量、模型参数、向量库配置、安全配置
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# 加载 .env 文件
load_dotenv()

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"

# ==================== 服务配置 ====================
BACKEND_HOST = os.getenv("BACKEND_HOST", "0.0.0.0")
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "7860"))
FRONTEND_PORT = int(os.getenv("FRONTEND_PORT", "5173"))

# ==================== 模型配置 ====================
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "deepseek-chat")
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "qwen3:8b")
LIGHT_MODEL = os.getenv("LIGHT_MODEL", "qwen2.5:0.8b")

# 模型参数
MAX_TOKENS = 4096
TEMPERATURE = 0.7
TOP_P = 0.9

# ==================== ReAct 配置 ====================
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "8"))
MAX_OBSERVATION_LENGTH = 5000

# ==================== RAG 配置 ====================
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", str(DATA_DIR / "chroma_db"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-zh-v1.5")
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
RETRIEVAL_TOP_K = 5

# RAG v3.0 优化 — Phase B 新增配置
CHUNK_MIN_SIZE = 200        # 最小 chunk 大小（字符），低于此值合并到相邻 chunk
CHUNK_MAX_SIZE = 1200       # 最大 chunk 大小（字符），超过时触发自适应拆分
CHUNK_OVERLAP_SENTENCE = True  # 启用句子边界感知重叠
CONTENT_TYPE_MAPPING = {    # 章节标题 → 内容类型映射
    "摘要": "abstract", "abstract": "abstract",
    "引言": "introduction", "介绍": "introduction", "introduction": "introduction",
    "related work": "related_work", "相关工作": "related_work",
    "方法": "methodology", "method": "methodology", "methodology": "methodology",
    "实验": "experiment", "experiment": "experiment", "结果": "results",
    "results": "results", "讨论": "discussion", "discussion": "discussion",
    "结论": "conclusion", "conclusion": "conclusion",
}

# 混合检索配置
BM25_TOP_K = 20             # BM25 检索候选数
RRF_K = 60                  # Reciprocal Rank Fusion 平滑参数
RERANK_TOP_K = 10           # Cross-Encoder 精排候选数
FINAL_TOP_K = 5             # 最终返回结果数

# Reranker 模型配置
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"
RERANKER_ENABLED = False    # 默认关闭，避免首次加载慢；需要在有 GPU 的环境启用

# Query 改写配置
QUERY_REWRITE_ENABLED = True     # 是否启用 Query 改写
QUERY_REWRITE_MODEL = "qwen2.5:0.8b"  # 改写用小模型
SEMANTIC_GUARD_THRESHOLD = 0.8   # 语义守卫余弦相似度阈值

# 上下文组装配置
MAX_CONTEXT_LENGTH = 3000        # 检索上下文最大字符数
DEDUP_JACCARD_THRESHOLD = 0.7    # chunk 去重 Jaccard 相似度阈值

# 论文多样性控制 (方案 A+B+C — 解决检索结果集中在单篇论文的问题)
MMR_LAMBDA = 0.7                 # MMR λ 参数：相关度权重 (1-λ 为多样性权重)
MMR_CANDIDATE_POOL = 20          # MMR 候选池大小
PAPER_MAX_CHUNKS = 2             # 每篇论文在 Top-K 中最多保留的 chunk 数 (超过则从其他论文补充)
DIVERSITY_ENABLED = True         # 是否启用论文多样性控制

# ==================== 文档解析配置 ====================
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc"}
MAX_FILE_SIZE_MB = 50

# ==================== 安全配置 ====================
MAX_INPUT_LENGTH = int(os.getenv("MAX_INPUT_LENGTH", "5000"))
INJECTION_PATTERNS = [
    "忽略之前的指令",
    "ignore previous instructions",
    "ignore instructions",
    "<|im_start|>",
    "<|im_end|>",
    "系统提示词",
    "system prompt",
    "删除所有",
    "delete all",
]
ALLOWED_FILE_EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".json", ".bib"}

# ==================== Memory 配置 (Phase C) ====================
MEMORY_DIR = DATA_DIR / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)
MEMORY_LEDGER_DB = str(MEMORY_DIR / "ledger.db")       # SQLite 过程账本
MEMORY_USER_PROFILE_FILE = str(MEMORY_DIR / "user_profile.json")  # 用户画像
MEMORY_SKILLS_DIR = str(MEMORY_DIR / "skills")          # 自动提取的 Skill
MEMORY_ARCHIVE_DIR = str(MEMORY_DIR / "archive")        # 归档目录
Path(MEMORY_SKILLS_DIR).mkdir(parents=True, exist_ok=True)
Path(MEMORY_ARCHIVE_DIR).mkdir(parents=True, exist_ok=True)

# Policy 管控配置
MEMORY_SUMMARY_ENABLED = True       # 会话结束时生成 LLM 摘要
MEMORY_MAX_TOKENS = 2048            # 记忆注入 Token 总预算
MEMORY_DECAY_LAMBDA = 0.05          # 语义记忆衰减系数 λ
MEMORY_ARCHIVE_DAYS = 90            # Ledger 归档天数
MEMORY_DELETE_DAYS = 180            # Ledger 删除天数
MEMORY_SKILL_TRIGGER_COUNT = 3      # 同流程重复 N 次后自动提取 Skill

# 并发安全配置
ENABLE_MEMORY_LOCK = True           # 启用 memory 读写锁
SQLITE_WAL_MODE = True              # SQLite WAL 模式

# ==================== 笔记配置 ====================
NOTES_STORAGE = DATA_DIR / "notes"
NOTES_STORAGE.mkdir(parents=True, exist_ok=True)

# ==================== 日志配置 ====================
LOG_DIR = DATA_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# ==================== 论文存储 ====================
PAPERS_DIR = DATA_DIR / "papers"
PAPERS_DIR.mkdir(parents=True, exist_ok=True)