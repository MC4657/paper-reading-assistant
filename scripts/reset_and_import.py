"""清除 RAG 知识库 + 重新批量入库 + 重启服务"""
import json, os, shutil, sys, time, urllib.request

BASE = "http://localhost:7860"
SAMPLE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "papers", "sample")
CHROMA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "chroma_db")

# ── 步骤1: 清除 ChromaDB ──
if os.path.exists(CHROMA_DIR):
    shutil.rmtree(CHROMA_DIR, ignore_errors=True)
    print("知识库已清除")
else:
    print("知识库目录不存在，无需清除")

# ── 步骤2: 重新导入 ──
print("\n等待后端就绪...")
for _ in range(10):
    try:
        urllib.request.urlopen(f"{BASE}/api/health", timeout=3)
        break
    except:
        time.sleep(2)
else:
    print("后端未就绪，跳过导入")
    sys.exit(1)

files = [(f, os.path.join(SAMPLE_DIR, f), os.path.splitext(f)[1].lower())
         for f in sorted(os.listdir(SAMPLE_DIR))
         if os.path.isfile(os.path.join(SAMPLE_DIR, f)) and os.path.splitext(f)[1].lower() == ".pdf"]

print(f"待入库: {len(files)} 篇\n")

ok = fail = 0
for i, (name, path, ext) in enumerate(files, 1):
    try:
        boundary = f"---Import{int(time.time()*1000)}"
        with open(path, "rb") as f:
            data = f.read()
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\nContent-Type: application/pdf\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(f"{BASE}/api/papers/upload", data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST")
        start = time.time()
        r = urllib.request.urlopen(req, timeout=600)
        resp = json.loads(r.read().decode())
        elapsed = time.time() - start
        if resp.get("success"):
            ok += 1
            print(f"[{i:2d}/{len(files)}] OK  {resp.get('title','?')[:45]}  chunks={resp.get('chunk_count',0)}  {elapsed:.1f}s")
        else:
            fail += 1
            print(f"[{i:2d}/{len(files)}] FAIL  {name[:45]}  {resp.get('error','?')[:80]}")
    except Exception as e:
        fail += 1
        print(f"[{i:2d}/{len(files)}] ERROR {name[:45]}  {str(e)[:80]}")

print(f"\n完成: 成功 {ok}/{len(files)}, 失败 {fail}")
