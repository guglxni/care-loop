# The shared demo: website and API in one container. See docs/deploy.md.
FROM public.ecr.aws/docker/library/node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM public.ecr.aws/docker/library/python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY backend/requirements.lock backend/requirements-serve.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock -r requirements-serve.lock
COPY backend/app backend/app
COPY intelligence intelligence
COPY hosted.py demo_site.py ./
COPY --from=web /web/dist web/dist
RUN useradd --system --uid 10001 demo
USER 10001
EXPOSE 8000
# One worker, because it rebuilds the sample charts when it starts.
CMD ["gunicorn", "demo_site:site", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "8", "--worker-tmp-dir", "/dev/shm", "--access-logfile", "-", "--access-logformat", "%(m)s %(U)s %(s)s %(L)ss"]
