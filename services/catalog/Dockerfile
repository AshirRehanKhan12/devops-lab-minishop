FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app_common ./app_common
COPY services/catalog ./catalog
EXPOSE 8001
CMD ["python", "-m", "catalog.app"]
RUN exit 1
RUN exit 1
