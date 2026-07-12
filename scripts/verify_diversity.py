"""验证 MMR 去偏 + 论文封顶效果（自包含：清库→导入→测试）"""
import asyncio, os, shutil, sys, time
sys.path.insert(0, ".")

# 清除 ChromaDB（确保单进程访问）
db_path = "data/chroma_db"
if os.path.exists(db_path):
    shutil.rmtree(db_path, ignore_errors=True)
    os.makedirs(db_path, exist_ok=True)

async def main():
    from config.settings import MMR_LAMBDA, PAPER_MAX_CHUNKS, DIVERSITY_ENABLED
    from backend.rag.rag_pipeline import rag_pipeline
    from backend.parser.document_parser import DocumentParser
    import glob, time

    print(f"配置: MMR_LAMBDA={MMR_LAMBDA}, PAPER_MAX_CHUNKS={PAPER_MAX_CHUNKS}, DIVERSITY_ENABLED={DIVERSITY_ENABLED}")

    # 批量导入论文
    sample_dir = "data/papers/sample"
    papers = sorted(glob.glob(os.path.join(sample_dir, "*.pdf")))
    print(f"\n导入 {len(papers)} 篇论文...")

    for i, path in enumerate(papers, 1):
        try:
            parse = DocumentParser.parse(path)
            if not parse["success"]:
                print(f"  [{i:2d}] SKIP: {parse.get('error','?')[:50]}")
                continue
            title = parse["title"]
            pages = parse.get("pages", [])
            pages_text = [p["text"] for p in pages] if pages else None
            result = await rag_pipeline.index_paper(
                paper_id=f"test_{i}", title=title,
                full_text=parse["full_text"], pages_text=pages_text,
            )
            print(f"  [{i:2d}] OK  chunks={result['chunk_count']}  {title[:40]}")
        except Exception as e:
            print(f"  [{i:2d}] FAIL: {str(e)[:60]}")

    # 测试多样性
    print("\n" + "=" * 60)
    print("测试 RAG 检索多样性")
    print("=" * 60)

    queries = [
        "遥感图像分割方法 DeepLab 改进",
        "无人机遥感监测 深度学习",
        "半监督学习 图像分割",
    ]

    for query in queries:
        start = time.time()
        results = await rag_pipeline.search(query=query, top_k=10)
        elapsed = time.time() - start

        titles = [r.get("metadata", {}).get("title", "?")[:50] for r in results]
        unique = list(dict.fromkeys(titles))
        max_per_paper = max([titles.count(t) for t in unique]) if unique else 0

        print(f"\nQuery: {query}")
        print(f"结果: {len(results)} chunks, {len(unique)} 篇论文, 最高单篇 {max_per_paper} 块, {elapsed:.1f}s")
        for j, t in enumerate(titles):
            score = results[j].get("score", 0)
            print(f"  [{j+1}] s={score:.3f}  {t}")

        if len(unique) >= 3 and max_per_paper <= 3:
            print(f">>> PASS: 多样性良好")
        elif len(unique) >= 2:
            print(f">>> WARN: 多样性一般")
        else:
            print(f">>> FAIL: 多样性不足")

asyncio.run(main())
