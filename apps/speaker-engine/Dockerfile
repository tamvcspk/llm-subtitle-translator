# The speaker engine (P21a, ADR-19): an optional side container, CPU only. Build from the repository root:
#   docker build -f apps/speaker-engine/Dockerfile -t speaker-engine .
# The pyannote model and the two face models are NOT in the image: mount them at /models (apps/speaker-engine/README.md).
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MEDIA_ROOT=/media \
    SPEAKER_PIPELINE_DIR=/models/pyannote \
    SPEAKER_FACE_DIR=/models/faces \
    SPEAKER_ENGINE_PORT=8765

WORKDIR /app
COPY apps/speaker-engine/requirements.txt /app/requirements.txt
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r /app/requirements.txt

COPY apps/speaker-engine/engine /app/engine

# Not run as root: it only reads the media folder and the model.
RUN useradd --system --no-create-home engine
USER engine

EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/status' % os.environ.get('SPEAKER_ENGINE_PORT','8765'),timeout=4)"
CMD ["python", "-m", "engine.server"]
