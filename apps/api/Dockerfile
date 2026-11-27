FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Optional Turso/libSQL support. Enable with:
# docker build --build-arg INSTALL_TURSO=true ...
ARG INSTALL_TURSO=false
COPY requirements-turso.txt .
RUN if [ "$INSTALL_TURSO" = "true" ]; then pip install --no-cache-dir -r requirements-turso.txt; fi

COPY app ./app
RUN mkdir -p /data

ENV DATABASE_URL=sqlite:////data/busfeed.db \
    APP_ENV=production \
    PORT=8000

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
