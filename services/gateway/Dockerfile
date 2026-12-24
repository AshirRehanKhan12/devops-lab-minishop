FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app_common ./app_common
COPY services/gateway ./gateway
EXPOSE 8000
CMD ["python", "-m", "gateway.app"]
