FROM node:22-slim AS ui
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY commerce.py main.py ./
COPY data/ ./data/
COPY scripts/seed.py ./scripts/seed.py
RUN if [ ! -f data/restaurants.json ] || [ ! -f data/dishes.json ] || [ ! -f data/intents.json ]; then python -c "import urllib.request; urllib.request.urlretrieve('https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip','/tmp/dataset.zip')" && python scripts/seed.py /tmp/dataset.zip && rm /tmp/dataset.zip; fi
COPY --from=ui /app/frontend/dist ./frontend/dist
ENV PORT=8000
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh","-c","uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
