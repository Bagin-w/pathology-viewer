# Einstellungen aus der .env im Projekt-Root.
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

S3_ENDPOINT = os.getenv("S3_ENDPOINT", "http://localhost:9000")
S3_ACCESS_KEY = os.environ["S3_ACCESS_KEY"]
S3_SECRET_KEY = os.environ["S3_SECRET_KEY"]
S3_BUCKET = os.getenv("S3_BUCKET", "slides")

# Wie viel s3fs pro Lesezugriff aus S3 holt (und im Speicher puffert).
# s3fs-Standard wären 50 MB: Dann landen kleine Slides beim Öffnen komplett im Speicher.
# 4 MB ist ein Kompromiss aus wenig übertragenen Daten und wenigen Anfragen (siehe README).
S3_BLOCK_SIZE = int(os.getenv("S3_BLOCK_SIZE_MB", "4")) * 1024 * 1024

# Kantenlänge der Deep-Zoom-Kacheln in Pixeln
TILE_SIZE = 256
JPEG_QUALITY = 85
