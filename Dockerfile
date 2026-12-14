FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends build-essential tesseract-ocr tesseract-ocr-eng tesseract-ocr-spa && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu torch sentence-transformers faiss-cpu
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY main.py ./main.py
COPY dashboard.py ./dashboard.py
COPY docs ./docs
COPY data ./data
COPY api.py ./api.py
COPY mcp_server.py ./mcp_server.py
COPY tools ./tools

EXPOSE 7860 8000 8501

CMD ["python", "main.py"]
