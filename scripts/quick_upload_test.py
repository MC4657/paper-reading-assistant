"""快速上传测试 — 单个PDF验证CUDA修复"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

BASE = "http://localhost:7860"
SAMPLE_DIR = r"d:\ai应用开发大作业\paper-reading-assistant\data\papers\sample"

pdf_files = [f for f in os.listdir(SAMPLE_DIR) if f.endswith('.pdf')]
print(f"找到 {len(pdf_files)} 个PDF文件")

# 测试第一个PDF
test_file = pdf_files[0]
filepath = os.path.join(SAMPLE_DIR, test_file)
print(f"测试上传: {test_file}")

boundary = f"---Test{int(time.time()*1000)}"
with open(filepath, "rb") as f:
    file_data = f.read()

body = (f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{test_file}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n").encode("utf-8") + file_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

req = urllib.request.Request(
    f"{BASE}/api/papers/upload", data=body,
    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    method="POST"
)

try:
    with urllib.request.urlopen(req, timeout=300) as r:
        result = json.loads(r.read().decode("utf-8"))
        print(f"上传结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        if result.get("success"):
            print("\n✓ CUDA 修复成功！PDF 上传正常")
            sys.exit(0)
        else:
            print(f"\n✗ 上传返回失败: {result.get('error')}")
            sys.exit(1)
except urllib.error.HTTPError as e:
    print(f"HTTP错误: {e.code} - {e.reason}")
    try:
        print(e.read().decode("utf-8"))
    except:
        pass
    sys.exit(1)
except Exception as e:
    print(f"上传失败: {e}")
    sys.exit(1)
