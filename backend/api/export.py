"""
导出 API — 笔记导出为 Markdown / JSON
"""
import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from config.settings import NOTES_STORAGE

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/export", tags=["export"])


@router.get("/notes/{paper_id}")
async def export_notes(
    paper_id: str,
    format: str = Query("md", pattern="^(md|json)$", description="导出格式"),
):
    """导出笔记"""
    try:
        notes_file = NOTES_STORAGE / f"{paper_id}.json"

        if not notes_file.exists():
            raise HTTPException(status_code=404, detail="未找到笔记")

        notes = json.loads(notes_file.read_text(encoding="utf-8"))

        if not notes:
            raise HTTPException(status_code=404, detail="没有笔记可导出")

        if format == "json":
            return PlainTextResponse(
                json.dumps(notes, ensure_ascii=False, indent=2),
                media_type="application/json",
                headers={"Content-Disposition": f"attachment; filename=notes_{paper_id}.json"},
            )

        # Markdown 格式
        md_lines = [
            f"# 论文笔记 - {paper_id}",
            f"",
            f"导出时间: {__import__('datetime').datetime.now().isoformat()}",
            f"笔记数量: {len(notes)}",
            f"",
            "---",
            "",
        ]

        for note in notes:
            md_lines.append(f"## 笔记 {note['id']}")
            md_lines.append(f"- **页码**: {note.get('page_number', 1)}")
            md_lines.append(f"- **分类**: {note.get('category', 'general')}")
            md_lines.append(f"- **创建时间**: {note.get('created_at', '')}")
            md_lines.append(f"")
            md_lines.append(note['content'])
            md_lines.append(f"")
            md_lines.append("---")
            md_lines.append("")

        md_content = "\n".join(md_lines)

        return PlainTextResponse(
            md_content,
            media_type="text/markdown",
            headers={"Content-Disposition": f"attachment; filename=notes_{paper_id}.md"},
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"导出笔记失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))