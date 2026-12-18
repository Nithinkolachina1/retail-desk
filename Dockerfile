FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG HYBRID=false
RUN if [ "$HYBRID" = true ]; then pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install sentence-transformers qdrant-client langfuse; fi
COPY *.py *.sql ./
COPY policies policies
CMD ["uvicorn","app:app","--host","0.0.0.0"]
