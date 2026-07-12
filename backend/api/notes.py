"""
笔记管理 API — 创建、列表、更新、删除
"""
import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from config.settings import NOTES_STORAGE

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/notes", tags=["notes"])


class NoteCreate(BaseModel):
    content: str
    page_number: int = 1
    highlight_rect: Optional[dict] = None
    category: str = "general"


class NoteUpdate(BaseModel):
    content: Optional[str] = None
    category: Optional[str] = None


def _get_notes_file(paper_id: str) -> Path:
    """获取笔记文件路径"""
    return NOTES_STORAGE / f"{paper_id}.json"


def _load_notes(paper_id: str) -> list[dict]:
    """加载笔记"""
    file_path = _get_notes_file(paper_id)
    if not file_path.exists():
        return []
    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_notes(paper_id: str, notes: list[dict]):
    """保存笔记"""
    file_path = _get_notes_file(paper_id)
    file_path.write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")


@router.post("/{paper_id}")
async def create_note(paper_id: str, note: NoteCreate):
    """创建笔记"""
    try:
        notes = _load_notes(paper_id)

        new_note = {
            "id": str(uuid.uuid4())[:8],
            "paper_id": paper_id,
            "content": note.content,
            "page_number": note.page_number,
            "highlight_rect": note.highlight_rect,
            "category": note.category,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }

        notes.append(new_note)
        _save_notes(paper_id, notes)

        return {"success": True, "note": new_note}

    except Exception as e:
        logger.error(f"创建笔记失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{paper_id}")
async def list_notes(paper_id: str):
    """获取笔记列表"""
    try:
        notes = _load_notes(paper_id)
        return {"success": True, "notes": notes, "count": len(notes)}
    except Exception as e:
        logger.error(f"获取笔记列表失败: {e}")
        return {"success": True, "notes": [], "count": 0}


@router.put("/{paper_id}/{note_id}")
async def update_note(paper_id: str, note_id: str, note: NoteUpdate):
    """更新笔记"""
    try:
        notes = _load_notes(paper_id)

        for existing in notes:
            if existing["id"] == note_id:
                if note.content is not None:
                    existing["content"] = note.content
                if note.category is not None:
                    existing["category"] = note.category
                existing["updated_at"] = datetime.now().isoformat()
                _save_notes(paper_id, notes)
                return {"success": True, "note": existing}

        raise HTTPException(status_code=404, detail="笔记不存在")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新笔记失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{paper_id}/{note_id}")
async def delete_note(paper_id: str, note_id: str):
    """删除笔记"""
    try:
        notes = _load_notes(paper_id)
        notes = [n for n in notes if n["id"] != note_id]
        _save_notes(paper_id, notes)
        return {"success": True, "message": "笔记已删除"}
    except Exception as e:
        logger.error(f"删除笔记失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))