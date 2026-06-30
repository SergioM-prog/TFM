# Build context = project root (gcloud builds submit .)
FROM python:3.11-slim

WORKDIR /app

# Dependencies
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App + transformer (importado por main.py)
COPY backend/main.py .
COPY data/ingestion/transformers/transform_credit.py .

# Config de datasets (ligera, sin kfp) — la usa el endpoint /retrain
COPY mlops/__init__.py ./mlops/__init__.py
COPY mlops/config ./mlops/config

EXPOSE 8080
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
