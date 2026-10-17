FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
RUN python -c "import tomllib; open('/tmp/requirements.txt','w').write('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" && pip install --no-cache-dir -r /tmp/requirements.txt
COPY . .
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
EXPOSE 8023
CMD ["uvicorn", "vietlegal.api:app", "--host", "0.0.0.0", "--port", "8023"]
