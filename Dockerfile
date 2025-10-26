FROM python:3.12-slim

# System deps for sounddevice/portaudio
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    portaudio19-dev \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

# Default environment variables (override with docker-compose or -e)
ENV PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=on

# Expose optional socket ports (when using mode=socket)
EXPOSE 12345 12346

CMD ["python", "main.py", "configs/openai_all.json"]


