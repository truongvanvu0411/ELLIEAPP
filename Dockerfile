FROM node:20-alpine AS web-builder

WORKDIR /build/web

COPY web/package*.json ./
RUN npm ci

COPY web/ ./
RUN npm run build


FROM python:3.11-slim AS app-runtime

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV ELLIE_WEB_HOST=0.0.0.0
ENV ELLIE_WEB_PORT=8002

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY font-montserrat ./font-montserrat
COPY main_web.py ./
COPY data ./data
COPY --from=web-builder /build/web/dist ./web/dist

EXPOSE 8002

CMD ["python", "main_web.py", "--host", "0.0.0.0", "--port", "8002"]
