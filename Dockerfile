FROM python:3.12-slim

WORKDIR /app
ENV PYTHONPATH=/app/src:/app/web PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_HOST=0.0.0.0 APP_PORT=8080
COPY src/ /app/src/
COPY web/ /app/web/

USER 65532:65532
EXPOSE 8080
HEALTHCHECK --interval=20s --timeout=3s --start-period=5s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"]
CMD ["python", "-m", "quotation_web"]
