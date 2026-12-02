FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    LOG_LEVEL=INFO

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY gamma_math.py main.py openapi.yaml demo.html ./
COPY static/ ./static/

EXPOSE 8080
CMD ["python", "main.py"]
