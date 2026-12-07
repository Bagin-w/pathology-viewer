"""Gemeinsame Test-Einrichtung.

Statt RustFS läuft für die Tests ein S3-Testserver (moto) im selben Prozess.
Die Tests brauchen also weder Docker noch die echte .env und verändern
keine echten Daten.
"""
import os
import socket

import pytest


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# Muss gesetzt sein, BEVOR app.config importiert wird (load_dotenv überschreibt
# bereits gesetzte Variablen nicht, die echte .env bleibt also unbenutzt).
PORT = _free_port()
os.environ.update(
    S3_ENDPOINT=f"http://127.0.0.1:{PORT}",
    S3_ACCESS_KEY="test",
    S3_SECRET_KEY="test",
    S3_BUCKET="slides-test",
    NO_PROXY="127.0.0.1,localhost",
)

import boto3  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from moto.server import ThreadedMotoServer  # noqa: E402

from app import config, slides  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def s3_server():
    """Startet den S3-Testserver einmal für alle Tests."""
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=PORT)
    server.start()
    yield
    server.stop()


@pytest.fixture
def s3(s3_server):
    """Leerer Bucket für jeden Test, damit sich Tests nicht gegenseitig beeinflussen."""
    client = boto3.client(
        "s3",
        endpoint_url=config.S3_ENDPOINT,
        aws_access_key_id="test",
        aws_secret_access_key="test",
        region_name="us-east-1",
    )
    client.create_bucket(Bucket=config.S3_BUCKET)
    slides.fs.invalidate_cache()
    slides.open_slide.cache_clear()
    yield client
    for obj in client.list_objects_v2(Bucket=config.S3_BUCKET).get("Contents", []):
        client.delete_object(Bucket=config.S3_BUCKET, Key=obj["Key"])
    client.delete_bucket(Bucket=config.S3_BUCKET)


@pytest.fixture
def client():
    return TestClient(app)
