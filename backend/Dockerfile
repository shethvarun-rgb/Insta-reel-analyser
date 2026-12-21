# Insta Reel Analyser – backend for a Hugging Face Space (Docker SDK, port 7860)
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces run containers as user 1000
RUN useradd -m -u 1000 user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface \
    PYTHONUNBUFFERED=1 \
    WHISPER_MODEL=small \
    DATA_DIR=/home/user/app/data \
    TEMP_DIR=/home/user/app/temp
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && mkdir -p /home/user/app/data /home/user/app/temp \
    && chown -R user:user /home/user/app

USER user
# Pre-download the speech-to-text model at build time so the first reel doesn't wait for it
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"

COPY --chown=user . .

EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860", "--workers", "1"]
