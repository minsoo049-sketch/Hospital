FROM python:3.11-bookworm
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y libatomic1
RUN python -m pip install --no-cache-dir -r requirements.txt
RUN python -m playwright install --with-deps chromium
COPY server.py build.py fatima.py seed.json manifest.webmanifest icon.png ./
ENV PORT=8000 PYTHONUNBUFFERED=1 DERMA_CACHE=/tmp/derma-cache.json
EXPOSE 8000
CMD ["python","server.py"]
