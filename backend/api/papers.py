"""
论文管理 API — 上传、列表、删除、获取详情
"""
import json
import logging
import os
import uuid
import shutil
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Form
from fastapi.responses import JSONResponse, FileResponse

from backend.parser.document_parser import DocumentParser
from backend.rag.rag_pipeline import rag_pipeline
from backend.rag.vector_store import vector_store
from backend.domain.smart_highlight import SmartHighlight
from backend.safety.safety_gate import safety_gate
from config.settings import PAPERS_DIR

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/papers", tags=["papers"])


@router.post("/upload")
async def upload_paper(file: UploadFile = File(...)):
    """上传论文 PDF/Word"""
    # 文件类型检查
    ok, err = safety_gate.check_file_extension(file.filename)
    if not ok:
        raise HTTPException(status_code=400, detail=err)

    try:
        # 保存文件
        paper_id = str(uuid.uuid4())[:8]
        ext = Path(file.filename).suffix.lower()
        save_path = PAPERS_DIR / f"{paper_id}{ext}"

        content = await file.read()
        save_path.write_bytes(content)

        # 解析文档
        parse_result = DocumentParser.parse(str(save_path))

        if not parse_result["success"]:
            return JSONResponse(
                status_code=400,
                content={"success": False, "error": parse_result["error"]},
            )

        # 索引到 RAG
        title = parse_result["title"]
        full_text = parse_result["full_text"]
        pages = parse_result.get("pages", [])
        pages_text = [p["text"] for p in pages] if pages else None

        index_result = await rag_pipeline.index_paper(
            paper_id=paper_id,
            title=title,
            full_text=full_text,
            pages_text=pages_text,
        )

        return {
            "success": True,
            "paper_id": paper_id,
            "title": title,
            "filename": file.filename,
            "page_count": parse_result.get("page_count", 0),
            "is_scanned": parse_result.get("is_scanned", False),
            "chunk_count": index_result.get("chunk_count", 0),
        }

    except Exception as e:
        logger.error(f"论文上传失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("")
async def list_papers():
    """获取论文列表"""
    try:
        papers = vector_store.get_all_papers()
        return {"success": True, "papers": papers, "count": len(papers)}
    except Exception as e:
        logger.error(f"获取论文列表失败: {e}")
        return {"success": True, "papers": [], "count": 0}


@router.get("/{paper_id}/file")
async def get_paper_file(paper_id: str):
    """获取原始 PDF/Word 文件"""
    for ext in [".pdf", ".docx", ".doc"]:
        file_path = PAPERS_DIR / f"{paper_id}{ext}"
        if file_path.exists():
            media_type = "application/pdf" if ext == ".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            return FileResponse(
                str(file_path),
                media_type=media_type,
                headers={"Content-Disposition": "inline"},
            )
    raise HTTPException(status_code=404, detail="论文文件不存在")


@router.get("/{paper_id}")
async def get_paper(paper_id: str):
    """获取论文详情和文本"""
    try:
        # 从 RAG 检索论文内容
        from backend.rag.embedder import embed_text
        results = vector_store.search(
            query_embedding=embed_text("abstract introduction"),
            top_k=20,
            paper_id=paper_id,
        )

        if not results:
            raise HTTPException(status_code=404, detail="论文不存在")

        meta = results[0]["metadata"]
        full_text = "\n\n".join([r["content"] for r in results])

        # 生成高亮数据
        highlights = []
        for r in results:
            page_highlights = SmartHighlight.analyze_page(r["content"])
            for h in page_highlights:
                h["page"] = r["metadata"].get("page_number", 1)
            highlights.extend(page_highlights)

        return {
            "success": True,
            "paper_id": paper_id,
            "title": meta.get("title", "未知"),
            "filename": meta.get("filename", "未知"),
            "page_count": meta.get("page_count", 0),
            "full_text": full_text[:50000],  # 限制返回长度
            "highlights": highlights[:50],   # 最多50个高亮
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取论文详情失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{paper_id}")
async def delete_paper(paper_id: str):
    """删除论文"""
    try:
        # 从向量库删除
        vector_store.delete_by_paper(paper_id)

        # 删除文件
        for ext in [".pdf", ".docx", ".doc"]:
            file_path = PAPERS_DIR / f"{paper_id}{ext}"
            if file_path.exists():
                file_path.unlink()

        return {"success": True, "message": f"论文 {paper_id} 已删除"}

    except Exception as e:
        logger.error(f"删除论文失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))