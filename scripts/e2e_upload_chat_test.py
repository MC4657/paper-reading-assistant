"""端到端测试：上传→列表→paper_id传递→提问→回答"""
import json
import os
import sys
import time
import urllib.request
import websocket

BASE = "http://localhost:7860"
WS_URL = "ws://localhost:7860/api/chat"
SAMPLE_DIR = r"d:\ai应用开发大作业\paper-reading-assistant\data\papers\sample"

# 1. 健康检查
print("1. 健康检查...")
r = urllib.request.urlopen(f"{BASE}/api/health", timeout=3)
print(f"   OK - {json.loads(r.read().decode()).get('version','?')}")

# 2. 上传一篇 PDF
print("\n2. 上传测试 PDF...")
pdf_path = os.path.join(SAMPLE_DIR, "MCANet：面向复杂场景遥感图像分割的多尺度上下文聚合网络 - 中国知网.pdf")
boundary = f"---E2E{int(time.time()*1000)}"
with open(pdf_path, "rb") as f:
    file_data = f.read()

body = (f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="test.pdf"\r\n'
        f"Content-Type: application/pdf\r\n\r\n").encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

req = urllib.request.Request(
    f"{BASE}/api/papers/upload", data=body,
    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    method="POST"
)
with urllib.request.urlopen(req, timeout=120) as r:
    up_result = json.loads(r.read().decode("utf-8"))
    print(f"   上传结果: success={up_result['success']}, paper_id={up_result['paper_id']}, title={up_result['title']}, chunks={up_result['chunk_count']}")
    paper_id = up_result["paper_id"]

# 3. 验证论文列表
print("\n3. 验证论文列表...")
r = urllib.request.urlopen(f"{BASE}/api/papers")
pl = json.loads(r.read().decode("utf-8"))
found = any(p["paper_id"] == paper_id for p in pl.get("papers", []))
print(f"   论文列表中找到: {found}, 总数={pl.get('count',0)}")

# 4. 验证论文可读（PDF 打开测试）
print("\n4. 验证论文可读...")
r = urllib.request.urlopen(f"{BASE}/api/papers/{paper_id}", timeout=30)
pd = json.loads(r.read().decode("utf-8"))
text_len = len(pd.get("full_text", ""))
print(f"   可读: text_len={text_len}, highlights={len(pd.get('highlights',[]))}, title={pd.get('title','')}")

# 5. WebSocket 聊天 — 带 paper_id（模拟前端正确传参）
print("\n5. WebSocket 聊天测试（带 paper_id）...")
ws = websocket.create_connection(WS_URL, timeout=30)
ready = ws.recv()
print(f"   WebSocket 就绪: {json.loads(ready).get('type','?')}")

# 发送带 paper_id 的消息
ws.send(json.dumps({"message": "这篇论文使用了什么方法", "paper_id": paper_id}))
print("   已发送: '这篇论文使用了什么方法' (paper_id=" + paper_id + ")")

events = []
for i in range(60):  # 最多等 60 个事件
    try:
        ws.settimeout(30)
        data = ws.recv()
        if data:
            evt = json.loads(data)
            evt_type = evt.get("type", "?")
            print(f"   [{i+1}] type={evt_type} content={evt.get('content','')[:80]}")
            events.append(evt)
            if evt_type in ("answer", "error"):
                break
    except Exception as e:
        print(f"   [{i+1}] recv 超时: {e}")
        break
ws.close()

# 6. 判定
print("\n" + "="*50)
has_answer = any(e.get("type") == "answer" for e in events)
answer_content = ""
for e in events:
    if e.get("type") == "answer":
        answer_content = e.get("content", "")

if has_answer:
    print(f"PASS: 收到回答")
    print(f"回答内容: {answer_content[:300]}")
else:
    print(f"FAIL: 未收到回答, events={len(events)}")
    for e in events:
        print(f"  type={e.get('type')} content={e.get('content','')[:120]}")

# 清理
try:
    req = urllib.request.Request(f"{BASE}/api/papers/{paper_id}", method="DELETE")
    urllib.request.urlopen(req, timeout=10)
    print(f"\n已清理测试论文 {paper_id}")
except:
    pass

sys.exit(0 if has_answer else 1)
