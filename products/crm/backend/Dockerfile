FROM python:3.11-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

FROM base AS dev
CMD ["python", "app.py"]

FROM base AS prod
ENV FLASK_DEBUG=0 \
    FLASK_ENV=production
RUN pip install --no-cache-dir gunicorn
CMD ["gunicorn", "-b", "0.0.0.0:5002", "--workers", "3", "--timeout", "60", "app:app"]
