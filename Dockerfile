FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/* && useradd --create-home app
WORKDIR /app
COPY --chown=app:app server.py index.html manifest.webmanifest sw.js icon-192.png icon-512.png ./
USER app
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
CMD ["python", "server.py"]
