# Dockerfile (MODÜLER YAPI İÇİN GÜNCELLENMİŞ VERSİYON)

# --- AŞAMA 1: Frontend'i Derle ---
FROM node:18-alpine AS builder
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build


# --- AŞAMA 2: Final Python İmajını Oluştur ---
FROM python:3.11-slim-bullseye
WORKDIR /app

RUN apt-get update && apt-get install -y \
    xvfb \
    x11vnc \
    websockify \
    procps \
    python3-tk \
    openssl \
    # PyGame için eklenenler
    libsdl2-2.0-0 \
    libsdl2-image-2.0-0 \
    libsdl2-mixer-2.0-0 \
    libsdl2-ttf-2.0-0 \
    ffmpeg \
    libsm6 \
    libxext6 \
    --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Install build dependencies for psycopg2
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# --- DOCKER CACHING İÇİN OPTİMİZASYON ---
# 1. Önce SADECE requirements.txt'yi kopyala.
# Bu dosya nadiren değişir.
COPY backend/requirements.txt .

# 2. Python paketlerini kur.
# requirements.txt değişmediği sürece Docker bu adımı tekrar çalıştırmaz,
RUN pip install --no-cache-dir -r requirements.txt

# 3. ŞİMDİ projenin geri kalanını kopyala.
# Kodda bir değişiklik yaptığınızda Docker build'i buradan başlar,
COPY backend/ .

COPY --from=builder /app/build ./static
RUN if [ -d static/static ]; then mv static/static/* static/ && rmdir static/static; fi

EXPOSE 5000
CMD ["python", "app.py"]