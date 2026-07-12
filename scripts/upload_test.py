import urllib.request
import os

pdf_path = r'd:\ai应用开发大作业\paper-reading-assistant\data\papers\attention_is_all_you_need.pdf'
boundary = '----TestBoundary123'
with open(pdf_path, 'rb') as f:
    file_data = f.read()

body = (
    f'--{boundary}\r\n'
    f'Content-Disposition: form-data; name="file"; filename="test.pdf"\r\n'
    f'Content-Type: application/pdf\r\n\r\n'
).encode() + file_data + f'\r\n--{boundary}--\r\n'.encode()

req = urllib.request.Request(
    'http://localhost:7860/api/papers/upload',
    data=body,
    headers={'Content-Type': f'multipart/form-data; boundary={boundary}'},
    method='POST'
)
with urllib.request.urlopen(req, timeout=120) as r:
    print('Upload result:', r.read().decode())

req2 = urllib.request.Request('http://localhost:7860/api/papers')
with urllib.request.urlopen(req2) as r2:
    print('Paper list:', r2.read().decode())