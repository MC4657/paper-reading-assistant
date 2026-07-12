"""
批量入库 sample 目录论文到 RAG 知识库
"""
import json
import os
import sys
import time
import urllib.request

BASE = "http://localhost:7860"
SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "papers", "sample")

# 检查后端
try:
    r = urllib.request.urlopen(f"{BASE}/api/health", timeout=3)
    print(f"后端状态: OK")
except Exception as e:
    print(f"后端未运行: {e}")
    sys.exit(1)


def upload_file(filepath, filename, ext):
    boundary = f"---BatchImport{int(time.time() * 1000)}"
    with open(filepath, "rb") as f:
        file_data = f.read()

    ct = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".doc": "application/msword",
    }.get(ext, "application/octet-stream")

    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {ct}\r\n\r\n"
    ).encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        f"{BASE}/api/papers/upload", data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read().decode("utf-8"))


# 收集 PDF
files = []
for f in sorted(os.listdir(SAMPLE_DIR)):
    fp = os.path.join(SAMPLE_DIR, f)
    if not os.path.isfile(fp):
        continue
    ext = os.path.splitext(f)[1].lower()
    if ext not in (".pdf",):
        continue
    files.append((f, fp, ext))

print(f"待入库论文: {len(files)} 篇\n")

ok = 0
fail = 0

for i, (name, path, ext) in enumerate(files, 1):
    try:
        start = time.time()
        resp = upload_file(path, name, ext)
        elapsed = time.time() - start

        if resp.get("success"):
            ok += 1
            print(f"[{i:2d}/{len(files)}] OK  {resp.get('title', '?')[:50]}  chunks={resp.get('chunk_count',0)}  {elapsed:.1f}s")
        else:
            fail += 1
            print(f"[{i:2d}/{len(files)}] FAIL  {name[:50]}  {resp.get('error', '?')[:80]}")
    except Exception as e:
        fail += 1
        print(f"[{i:2d}/{len(files)}] ERROR {name[:50]}  {str(e)[:80]}")

print(f"\n完成: 成功 {ok}/{len(files)}, 失败 {fail}")
