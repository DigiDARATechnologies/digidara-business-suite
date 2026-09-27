FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app/backend

RUN addgroup --system app && adduser --system --ingroup app --home /app app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip==26.2.1 \
    && pip install --no-cache-dir --requirement requirements.txt

COPY --chown=app:app backend/ /app/backend/
COPY --chown=app:app ["client/public/DD logo.jpg", "/app/backend/assets/DD logo.jpg"]
COPY --chown=app:app scripts/ /app/scripts/
RUN mkdir -p \
      /app/backend/private_uploads/documents \
      /app/backend/private_uploads/profile_pictures \
    && chown -R app:app /app \
    && chmod 0555 /app/scripts/start-backend.sh

USER app
EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/ready', timeout=3)" || exit 1

CMD ["/app/scripts/start-backend.sh"]
