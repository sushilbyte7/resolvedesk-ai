# ResolveDesk AI — single-container production image (Render free tier).
# Stage 1 builds the React frontend (Satoshi fonts are downloaded at build
# time by frontend/scripts/fetch-fonts.mjs — the repo itself stays text-only).
# Stage 2 runs Django + gunicorn and serves the built SPA via WhiteNoise,
# so one process on one port ($PORT) is the whole deployment.

FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_DEBUG=0 \
    FRONTEND_DIST=/app/frontend_dist \
    FASTEMBED_CACHE_DIR=/app/.cache/fastembed \
    PORT=10000
WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# Bake the embedding model (~90 MB) into the image so first boot does not
# wait on a download. Ephemeral disk would lose a runtime download anyway.
RUN python -c "from fastembed import TextEmbedding; \
    TextEmbedding(model_name='sentence-transformers/all-MiniLM-L6-v2', \
                  cache_dir='/app/.cache/fastembed')"

COPY backend/ ./
COPY --from=frontend /build/dist ./frontend_dist
COPY entrypoint.sh ./entrypoint.sh
RUN chmod +x entrypoint.sh && python manage.py collectstatic --noinput

EXPOSE 10000
CMD ["./entrypoint.sh"]
