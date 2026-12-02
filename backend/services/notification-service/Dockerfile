# Build from backend/:  docker build -f services/notification-service/Dockerfile -t surakshahub/notification-service .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv
RUN groupadd --system app && useradd --system --gid app --home-dir /srv app

COPY libs/suraksha-common /tmp/suraksha-common
RUN pip install /tmp/suraksha-common && rm -rf /tmp/suraksha-common
COPY services/notification-service/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt
COPY services/notification-service/app ./app

USER app
EXPOSE 8007
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8007/health', timeout=2).status == 200 else 1)"]
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8007", "--proxy-headers"]
