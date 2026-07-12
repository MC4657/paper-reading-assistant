"""
联网搜索 API
"""
import logging
import ssl
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

from fastapi import APIRouter, HTTPException, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("/paper")
async def search_papers(
    q: str = Query(..., description="搜索关键词"),
    max_results: int = Query(5, ge=1, le=20, description="最大结果数"),
):
    """联网搜索 arxiv 论文"""
    try:
        base_url = "http://export.arxiv.org/api/query"
        params = {
            "search_query": f"all:{q}",
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        url = f"{base_url}?{urllib.parse.urlencode(params)}"

        req = urllib.request.Request(url, headers={"User-Agent": "PaperReadingAssistant/3.0"})
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(req, timeout=15, context=ctx) as response:
            xml_data = response.read().decode("utf-8")

        root = ET.fromstring(xml_data)
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "arxiv": "http://arxiv.org/schemas/atom",
        }

        entries = root.findall("atom:entry", ns)
        results = []

        for entry in entries[:max_results]:
            title = entry.find("atom:title", ns)
            summary = entry.find("atom:summary", ns)
            link = entry.find("atom:id", ns)
            published = entry.find("atom:published", ns)

            authors = []
            for author in entry.findall("atom:author", ns):
                name = author.find("atom:name", ns)
                if name is not None:
                    authors.append(name.text)

            results.append({
                "title": title.text.strip() if title is not None else "未知",
                "summary": summary.text.strip()[:500] if summary is not None else "",
                "url": link.text.strip() if link is not None else "",
                "published": published.text[:10] if published is not None else "",
                "authors": authors[:5],
            })

        return {
            "success": True,
            "results": results,
            "count": len(results),
            "query": q,
        }

    except Exception as e:
        logger.warning(f"联网搜索失败: {e}")
        return {
            "success": False,
            "results": [],
            "count": 0,
            "query": q,
            "error": "联网搜索暂时不可用，请稍后重试",
            "detail": str(e)[:200],
        }