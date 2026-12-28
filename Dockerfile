FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
RUN pip install --no-cache-dir poetry==2.5.3 && poetry config virtualenvs.create false
COPY backend/pyproject.toml backend/poetry.lock ./
RUN poetry install --only main --no-root --no-cache
COPY backend/dotsearch ./dotsearch
RUN poetry install --only-root
COPY --from=frontend /frontend/dist /app/static
ENV STATIC_DIR=/app/static PYTHONUNBUFFERED=1
USER nobody
EXPOSE 8000
CMD ["dotsearch", "serve", "--host", "0.0.0.0"]
