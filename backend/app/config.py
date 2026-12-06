# Einstellungen aus der .env im Projekt-Root.
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

S3_ENDPOINT = os.getenv("S3_ENDPOINT", "http://localhost:9000")
S3_ACCESS_KEY = os.environ["S3_ACCESS_KEY"]
S3_SECRET_KEY = os.environ["S3_SECRET_KEY"]
S3_BUCKET = os.getenv("S3_BUCKET", "slides")

# Kantenlänge der Deep-Zoom-Kacheln in Pixeln
TILE_SIZE = 256
JPEG_QUALITY = 85
