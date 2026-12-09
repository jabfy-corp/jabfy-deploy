FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/models \
    JABFY_STT_HTTP_ENABLED=true JABFY_STT_HTTP_HOST=0.0.0.0
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libportaudio2 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 jabfy && useradd --create-home --uid 10001 --gid jabfy jabfy \
    && install -d -o jabfy -g jabfy /models
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY sttd/ sttd/
COPY templates/ sttd/templates/
USER jabfy
EXPOSE 5000
CMD ["python", "-m", "sttd"]
