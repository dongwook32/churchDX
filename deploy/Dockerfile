FROM node:24-bookworm-slim AS web
WORKDIR /build/apps/web
COPY apps/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY apps/web/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production AI_MODE=demo ALLOW_EXTERNAL_AI=false
WORKDIR /srv/church/apps/api
COPY apps/api/requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY apps/api/app ./app
COPY deploy/serve.py ./
COPY --from=web /build/apps/web/dist ./web
USER 10001:10001
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn serve:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log"]
