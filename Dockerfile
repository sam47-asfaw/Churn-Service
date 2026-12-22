FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY churn_service ./churn_service

RUN useradd --create-home app
USER app

EXPOSE 8080
CMD ["waitress-serve", "--host=0.0.0.0", "--port=8080", "churn_service.app:app"]
