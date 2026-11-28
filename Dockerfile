# App Harness Agent (FastAPI + 3 MCP server con). Bản CPU: không có torch/Qwen3-reranker → search_policy tự rơi về router + TF-IDF (số RAG khác bản GPU, xem README).
# Build:  docker build -t harness-agent .     Chạy: docker compose -f monitoring/docker-compose.yml up -d
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8 PIP_NO_CACHE_DIR=1 \
    HARNESS_DB_PATH=/app/data/team4shop.db
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
RUN useradd -m app && mkdir -p /app/data /app/runs && chown -R app /app/data /app/runs
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
