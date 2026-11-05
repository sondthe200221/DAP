FROM ollama/ollama:0.34.2
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir fastapi==0.143.2 uvicorn==0.54.0 httpx==0.28.1
WORKDIR /app
COPY server.py /app/server.py
RUN mkdir -p /models /home/user && chown -R 1000:1000 /models /home/user /app
ENV PATH=/opt/venv/bin:$PATH HOME=/home/user OLLAMA_HOST=127.0.0.1:11434 OLLAMA_MODELS=/models OLLAMA_NUM_PARALLEL=1 OLLAMA_NO_CLOUD=true
USER 1000
EXPOSE 7860
ENTRYPOINT ["python", "/app/server.py"]
