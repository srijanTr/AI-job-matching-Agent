FROM python:3.12-slim

WORKDIR /srv/backend

# System deps are not required for the pinned wheel set; keep image slim.
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ml/data /srv/ml/data
COPY backend/app app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]