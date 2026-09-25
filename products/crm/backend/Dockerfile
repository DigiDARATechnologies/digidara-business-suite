FROM python:3.11-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN groupadd --gid 10001 crm \
    && useradd --uid 10001 --gid crm --create-home --shell /usr/sbin/nologin crm \
    && mkdir -p /app/customer_documents \
    && chown -R crm:crm /app /home/crm
COPY --chown=crm:crm . .

FROM base AS dev
USER 10001:10001
CMD ["python", "app.py"]

FROM base AS prod
ENV FLASK_DEBUG=0 \
    FLASK_ENV=production
RUN pip install --no-cache-dir gunicorn
USER 10001:10001
CMD ["gunicorn", "-b", "0.0.0.0:5002", "--workers", "3", "--timeout", "60", "app:app"]
