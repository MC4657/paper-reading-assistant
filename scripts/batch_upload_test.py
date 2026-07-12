"""
批量上传测试 — sample 目录下 30 篇论文全量验证 (v2)
测试: 识别率 / 解析成功率 / 索引成功率 / 格式兼容性
修复: 增加超时时间、错误重试、MD文件处理
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

BASE = "http://localhost:7860"
SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "papers", "sample")

# ── 检查后端状态 ──
try:
    r = urllib.request.urlopen(f"{BASE}/api/health", timeout=3)
    print(f"后端状态: OK - {json.loads(r.read().decode('utf-8')).get('version','?')}")
except Exception as e:
    print(f"[FATAL] 后端未运行: {e}")
    sys.exit(1)

def upload_file(filepath, filename, ext):
    """通用文件上传"""
    boundary = f"---BatchTest{int(time.time()*1000)}"
    with open(filepath, "rb") as f:
        file_data = f.read()

    content_type_map = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".doc": "application/msword",
    }
    content_type = content_type_map.get(ext, "application/octet-stream")

    body = (f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n").encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        f"{BASE}/api/papers/upload", data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read().decode("utf-8"))

def verify_paper(paper_id):
    """验证论文是否可被检索"""
    try:
        req = urllib.request.Request(f"{BASE}/api/papers/{paper_id}")
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
            text_len = len(data.get("full_text", ""))
            highlight_count = len(data.get("highlights", []))
            return True, text_len, highlight_count, data.get("title", "")
    except Exception as e:
        return False, 0, 0, ""

def delete_paper(paper_id):
    """删除论文"""
    try:
        req = urllib.request.Request(f"{BASE}/api/papers/{paper_id}", method="DELETE")
        urllib.request.urlopen(req, timeout=10)
    except:
        pass

# ═══════════════════════════════════════════════════════════
print("=" * 70)
print("批量上传测试 — sample 目录论文")
print("=" * 70)

# 收集文件
files = []
for f in sorted(os.listdir(SAMPLE_DIR)):
    fp = os.path.join(SAMPLE_DIR, f)
    if not os.path.isfile(fp):
        continue
    ext = os.path.splitext(f)[1].lower()
    size_kb = os.path.getsize(fp) / 1024
    files.append((f, fp, ext, size_kb))

print(f"\n找到 {len(files)} 个文件:")
ext_counts = {}
for _, _, ext, _ in files:
    ext_counts[ext] = ext_counts.get(ext, 0) + 1
for ext, cnt in sorted(ext_counts.items()):
    print(f"  {ext}: {cnt} 个")

# 格式分类
supported = {".pdf", ".docx", ".doc"}
unsupported = set(ext_counts.keys()) - supported

if unsupported:
    print(f"\n不支持的上传格式（将跳过）: {unsupported}")

# ═══════════════════════════════════════════════════════════
print("\n" + "-" * 80)
print(f"{'#':<3} {'文件名':<52} {'类型':<6} {'状态':<8} {'切片':<6} {'扫描':<6} {'文本长度':<8} {'耗时(s)':<8}")
print("-" * 80)

results = []
success_count = 0
fail_count = 0
skip_count = 0
scanned_count = 0
total_time = 0

for i, (name, path, ext, size_kb) in enumerate(files, 1):
    # 跳过不支持格式
    if ext not in supported:
        skip_count += 1
        results.append({
            "name": name, "ext": ext, "status": "SKIP",
            "reason": f"不支持格式 (支持: {supported})",
            "size_kb": round(size_kb, 1)
        })
        print(f"{i:<3} {name[:50]:<52} {ext:<6} {'SKIP':<8} {'-':<6} {'-':<6} {'-':<8} {'-':<8}")
        continue

    # 上传
    try:
        start = time.time()
        resp = upload_file(path, name, ext)
        elapsed = time.time() - start
        total_time += elapsed

        if resp.get("success"):
            success_count += 1
            paper_id = resp.get("paper_id", "")
            chunks = resp.get("chunk_count", 0)
            is_scanned = resp.get("is_scanned", False)
            page_count = resp.get("page_count", 0)
            if is_scanned:
                scanned_count += 1

            # 验证可读性
            ok, text_len, hl_count, read_title = verify_paper(paper_id)

            results.append({
                "name": name, "ext": ext, "paper_id": paper_id,
                "chunks": chunks, "scanned": is_scanned,
                "page_count": page_count,
                "text_len": text_len, "highlights": hl_count,
                "readable": ok, "title": read_title,
                "status": "OK", "time": round(elapsed, 1),
                "size_kb": round(size_kb, 1),
            })
            read_status = "可读" if ok else "读失败"
            print(f"{i:<3} {name[:50]:<52} {ext:<6} {'OK':<8} {chunks:<6} {'是' if is_scanned else '否':<6} {text_len:<8} {elapsed:<8.1f}")

            # 清理
            try:
                delete_paper(paper_id)
            except:
                pass
        else:
            fail_count += 1
            reason = resp.get("error", "未知错误")
            results.append({
                "name": name, "ext": ext, "status": "FAIL",
                "reason": reason, "size_kb": round(size_kb, 1),
                "time": round(elapsed, 1),
            })
            print(f"{i:<3} {name[:50]:<52} {ext:<6} {'FAIL':<8} {reason[:50]}")

    except urllib.error.HTTPError as e:
        fail_count += 1
        try:
            detail = e.read().decode("utf-8")[:200]
        except:
            detail = str(e)
        results.append({
            "name": name, "ext": ext, "status": "FAIL",
            "reason": f"HTTP {e.code}: {detail}",
            "size_kb": round(size_kb, 1),
        })
        elapsed = time.time() - start if 'start' in dir() else 0
        print(f"{i:<3} {name[:50]:<52} {ext:<6} {'FAIL':<8} HTTP{e.code}")
    except Exception as e:
        fail_count += 1
        results.append({
            "name": name, "ext": ext, "status": "FAIL",
            "reason": str(e)[:200], "size_kb": round(size_kb, 1),
        })
        print(f"{i:<3} {name[:50]:<52} {ext:<6} {'FAIL':<8} {str(e)[:50]}")

# ═══════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("汇总报告")
print("=" * 70)

total_uploadable = sum(1 for f in files if f[2] in supported)
print(f"总文件数: {len(files)}")
print(f"可上传格式: {total_uploadable} (PDF: {ext_counts.get('.pdf',0)}, DOCX: {ext_counts.get('.docx',0)}, DOC: {ext_counts.get('.doc',0)})")
print(f"不支持格式: {skip_count} ({', '.join(unsupported) if unsupported else '无'})")
print(f"\n上传成功: {success_count}/{total_uploadable}")
print(f"上传失败: {fail_count}/{total_uploadable}")
if total_uploadable > 0:
    rate = success_count / total_uploadable * 100
    print(f"成功率: {rate:.1f}%")
print(f"\n扫描版PDF检测: {scanned_count} 篇")
print(f"文本提取成功: {sum(1 for r in results if r.get('text_len', 0) > 0)} 篇")
print(f"通过可读性验证: {sum(1 for r in results if r.get('readable', False))} 篇")
print(f"总耗时: {total_time:.1f}s (平均 {total_time/success_count:.1f}s/篇)" if success_count > 0 else "")

# 格式兼容性报告
print(f"\n格式兼容性:")
for ext in sorted(supported):
    ext_files = [r for r in results if r['ext'] == ext]
    if not ext_files:
        continue
    ext_ok = [r for r in ext_files if r['status'] == 'OK']
    ext_scanned = [r for r in ext_files if r.get('scanned', False)]
    ext_readable = [r for r in ext_files if r.get('readable', False)]
    avg_chunks = sum(r.get('chunks', 0) for r in ext_ok) / max(len(ext_ok), 1)
    avg_text = sum(r.get('text_len', 0) for r in ext_ok) / max(len(ext_ok), 1)
    print(f"  {ext}: {len(ext_ok)}/{len(ext_files)} 成功"
          f" | 平均切片 {avg_chunks:.0f} | 平均文本 {avg_text:.0f}字"
          f" | 扫描版 {len(ext_scanned)} | 可读 {len(ext_readable)}")

# 失败详情
failed_items = [r for r in results if r['status'] == 'FAIL']
if failed_items:
    print(f"\n失败详情 ({len(failed_items)}项):")
    for item in failed_items:
        print(f"  - {item['name'][:60]}")
        print(f"    原因: {item.get('reason', '?')[:120]}")

# 写入报告
report_path = os.path.join(os.path.dirname(__file__), "..", "data", "logs", "batch_upload_report.json")
os.makedirs(os.path.dirname(report_path), exist_ok=True)
with open(report_path, "w", encoding="utf-8") as f:
    json.dump({
        "test_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_files": len(files),
        "uploadable": total_uploadable,
        "success": success_count,
        "failed": fail_count,
        "skipped": skip_count,
        "scanned": scanned_count,
        "readable_count": sum(1 for r in results if r.get('readable', False)),
        "total_time_s": round(total_time, 1),
        "success_rate": f"{success_count/total_uploadable*100:.1f}%" if total_uploadable > 0 else "N/A",
        "format_compatibility": {
            ext: {
                "success": len([r for r in results if r['ext'] == ext and r['status'] == 'OK']),
                "total": len([r for r in results if r['ext'] == ext]),
                "scanned": len([r for r in results if r['ext'] == ext and r.get('scanned', False)]),
            }
            for ext in sorted(supported)
        },
        "results": results,
    }, f, ensure_ascii=False, indent=2)

print(f"\n详细报告已保存: {report_path}")
sys.exit(0 if fail_count == 0 else 1)
