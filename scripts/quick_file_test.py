"""Quick test: upload PDF, verify Content-Disposition header is inline"""
import urllib.request, json, os, sys

BASE = "http://localhost:7860"
SAMPLE = r"d:\ai应用开发大作业\paper-reading-assistant\data\papers\sample"

pdf_path = None
for f in os.listdir(SAMPLE):
    if f.endswith(".pdf"):
        pdf_path = os.path.join(SAMPLE, f)
        break
if not pdf_path:
    print("No PDF found")
    sys.exit(1)

print(f"Using: {os.path.basename(pdf_path)}")

boundary = "---E2EQUICK"
with open(pdf_path, "rb") as f:
    data = f.read()

body = (
    f"--{boundary}\r\n"
    'Content-Disposition: form-data; name="file"; filename="test.pdf"\r\n'
    "Content-Type: application/pdf\r\n\r\n"
).encode() + data + f"\r\n--{boundary}--\r\n".encode()

req = urllib.request.Request(
    f"{BASE}/api/papers/upload", data=body,
    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, method="POST",
)
with urllib.request.urlopen(req, timeout=120) as r:
    result = json.loads(r.read())
    pid = result["paper_id"]
    print(f"Upload OK: id={pid}, chunks={result['chunk_count']}")

# Check Content-Disposition header
req = urllib.request.Request(f"{BASE}/api/papers/{pid}/file", method="GET")
with urllib.request.urlopen(req, timeout=10) as r:
    cd = r.headers.get("Content-Disposition", "(none)")
    ct = r.headers.get("Content-Type", "")
    sz = len(r.read())
    print(f"Content-Disposition: {cd}")
    print(f"Content-Type: {ct}, size={sz}")
    if "attachment" in cd:
        print("FAIL: Content-Disposition is 'attachment' instead of 'inline'!")
        sys.exit(1)
    print("OK: inline mode, browser will render PDF directly")

# Cleanup
req = urllib.request.Request(f"{BASE}/api/papers/{pid}", method="DELETE")
urllib.request.urlopen(req, timeout=5)
print("Cleanup OK. ALL PASSED")
