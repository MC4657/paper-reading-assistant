import importlib.util
mods = ['fastapi','uvicorn','chromadb','sentence_transformers','openai','fitz','pdfplumber','docx','websockets','dotenv','pydantic']
for m in mods:
    ok = importlib.util.find_spec(m) is not None
    print(f"{m}: {'OK' if ok else 'MISSING'}")