"""
工具 ⑦: paper_search_web — 联网搜索论文
"""
import logging

from backend.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


class PaperSearchWebTool(BaseTool):
    name = "paper_search_web"
    description = "联网搜索论文：在 arxiv 和 Semantic Scholar 上搜索论文。参数: query(搜索关键词), max_results(最大结果数,默认5)"
    requires_paper = False

    async def execute(self, **kwargs) -> dict:
        query = kwargs.get("query", "")
        max_results = kwargs.get("max_results", 5)

        if not query:
            return {"success": False, "result": "", "error": "搜索关键词不能为空"}

        try:
            # 使用 arxiv API 搜索
            import ssl
            import urllib.request
            import urllib.parse
            import xml.etree.ElementTree as ET

            base_url = "http://export.arxiv.org/api/query"
            params = {
                "search_query": f"all:{query}",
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

            # 解析 XML
            root = ET.fromstring(xml_data)
            ns = {
                "atom": "http://www.w3.org/2005/Atom",
                "arxiv": "http://arxiv.org/schemas/atom",
            }

            entries = root.findall("atom:entry", ns)
            if not entries:
                return {
                    "success": True,
                    "result": f"未找到与「{query}」相关的论文。",
                    "error": None,
                }

            results = []
            for entry in entries[:max_results]:
                title = entry.find("atom:title", ns)
                summary = entry.find("atom:summary", ns)
                link = entry.find("atom:id", ns)

                authors = []
                for author in entry.findall("atom:author", ns):
                    name = author.find("atom:name", ns)
                    if name is not None:
                        authors.append(name.text)

                results.append({
                    "title": title.text.strip() if title is not None else "未知",
                    "summary": summary.text.strip()[:300] if summary is not None else "",
                    "url": link.text.strip() if link is not None else "",
                    "authors": ", ".join(authors[:3]),
                })

            formatted = []
            for i, r in enumerate(results, 1):
                formatted.append(
                    f"**{i}. {r['title']}**\n"
                    f"作者: {r['authors']}\n"
                    f"摘要: {r['summary']}...\n"
                    f"链接: {r['url']}"
                )

            return {
                "success": True,
                "result": "\n\n---\n\n".join(formatted),
                "error": None,
            }

        except Exception as e:
            logger.error(f"paper_search_web 失败: {e}")
            return {
                "success": False,
                "result": "",
                "error": f"搜索失败: {e}。请检查网络连接后重试。",
            }