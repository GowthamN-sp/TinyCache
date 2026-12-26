FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TINYCACHE_CONTAINER=1
WORKDIR /app
RUN mkdir /data && chown 10001:10001 /data
COPY tinycache ./tinycache
USER 10001:10001
EXPOSE 6380 8787
CMD ["python", "-m", "tinycache", "server", "--dashboard", "8787", "--snapshot", "/data/cache.json", "--autosave", "15"]
