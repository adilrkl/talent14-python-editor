# backend/config.py
from pathlib import Path
import os

class AppConfig:
    # --- Dizin ve Dosya Ayarları ---
    USER_FILES_PARENT_DIR = Path('/app/user_files')
    STATIC_FOLDER = 'static'
    
    # --- Temizlik Ayarları ---
    INACTIVITY_THRESHOLD_HOURS = 24
    CLEANUP_INTERVAL_HOURS = 1
    INACTIVITY_THRESHOLD_SECONDS = INACTIVITY_THRESHOLD_HOURS * 3600
    CLEANUP_INTERVAL_SECONDS = CLEANUP_INTERVAL_HOURS * 3600

    # --- Socket.IO Ayarları ---
    SOCKETIO_SETTINGS = {
        "cors_allowed_origins": "*",
        "ping_timeout": 20,
        "ping_interval": 10,
        "max_http_buffer_size": 10 * 1024 * 1024
    }

    # --- Kod Yürütme Ayarları ---
    DEFAULT_PYTHON_CODE = """import pygame
import sys

# Ekran boyutları
WIDTH, HEIGHT = 800, 600
BG_COLOR = (40, 42, 54) # Dracula Orchid
PLAYER_COLOR = (255, 121, 198) # Dracula Pink
PLAYER_SIZE = 100

# Pygame'i başlat
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Pygame Test Ekranı")
clock = pygame.time.Clock()

# Oyuncu başlangıç pozisyonu
player_x = (WIDTH - PLAYER_SIZE) // 2
player_y = (HEIGHT - PLAYER_SIZE) // 2

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill(BG_COLOR)
    pygame.draw.rect(screen, PLAYER_COLOR, (player_x, player_y, PLAYER_SIZE, PLAYER_SIZE))
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()
"""
    
    # --- S3 Configuration ---
    # Lokal geliştirme: MinIO kullanın -> S3_ENDPOINT_URL=http://minio:9000
    # AWS Production: S3_ENDPOINT_URL'i BOŞ bırakın (None) ve IAM role/keys kullanın
    S3_ENDPOINT_URL = os.getenv('S3_ENDPOINT_URL')  # None => boto3 default (AWS S3)
    S3_ACCESS_KEY_ID = os.getenv('S3_ACCESS_KEY_ID', 'minioadmin')
    S3_SECRET_ACCESS_KEY = os.getenv('S3_SECRET_ACCESS_KEY', 'minioadmin')
    S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME', 'user-files')
    # Opsiyonel: AWS S3 kullanımı için bölge ve imza versiyonu
    S3_REGION_NAME = os.getenv('S3_REGION_NAME')  # örn: 'eu-central-1'
    S3_SIGNATURE_VERSION = os.getenv('S3_SIGNATURE_VERSION', 's3v4')