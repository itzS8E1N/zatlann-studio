FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fontconfig ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt && python -m playwright install --with-deps chromium
COPY . .
RUN mkdir -p /usr/share/fonts/truetype/myanmar && cp fonts/*.ttf /usr/share/fonts/truetype/myanmar/ && fc-cache -f
# keep yt-dlp fresh (TikTok changes often)
CMD pip install -q -U yt-dlp >/dev/null 2>&1; uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips "*"
