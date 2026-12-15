FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && python -m playwright install --with-deps chromium
RUN python -m playwright install --with-deps chromium
COPY server.py build.py fatima.py seed.json manifest.webmanifest icon.png ./
ENV PORT=8000 PYTHONUNBUFFERED=1 DERMA_CACHE=/tmp/derma-cache.json
EXPOSE 8000
CMD ["python","server.py"]
