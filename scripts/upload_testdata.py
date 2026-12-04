"""
Lädt DICOM-Test-Slides von OpenSlide herunter und in den S3-Speicher hoch.
Aufruf:  python scripts/upload_testdata.py Leica-4 JP2K-33003-1-v2
"""
import os
import sys
import urllib.request
import zipfile
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from dotenv import load_dotenv

BASE_URL = "https://openslide.cs.cmu.edu/download/openslide-testdata/DICOM/"
BUCKET = "slides"
ROOT = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR = ROOT / "data" / "downloads"


def download(name: str) -> Path:
    # Lädt <name>.zip herunter, falls es noch nicht lokal liegt
    target = DOWNLOAD_DIR / f"{name}.zip"
    if target.exists():
        print(f"{target.name} schon vorhanden, überspringe Download")
        return target
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Lade {target.name} herunter ...")
    tmp = target.with_suffix(".part")
    urllib.request.urlretrieve(BASE_URL + target.name, tmp)
    # erst umbenennen, wenn der Download komplett ist
    tmp.rename(target)
    return target


def is_dicom(head: bytes) -> bool:
    # DICOM-Dateien haben 128 Byte Vorspann, dann die Kennung 'DICM'
    return head[128:132] == b"DICM"


def ensure_bucket(s3) -> None:
    try:
        s3.head_bucket(Bucket=BUCKET)
    except ClientError:
        s3.create_bucket(Bucket=BUCKET)
        print(f"Bucket '{BUCKET}' angelegt")


def upload(s3, name: str, zip_path: Path) -> None:
    # Lädt alle DICOM-Dateien aus dem ZIP nach slides/<name>/ hoch.
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            with zf.open(info) as f:
                if not is_dicom(f.read(132)):
                    continue
            key = f"{name}/{Path(info.filename).name}"
            # direkt aus dem ZIP streamen, ohne zu entpacken
            with zf.open(info) as f:
                s3.upload_fileobj(f, BUCKET, key)
            print(f"  -> s3://{BUCKET}/{key}")


def main(names: list[str]) -> None:
    load_dotenv(ROOT / ".env")
    s3 = boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT", "http://localhost:9000"),
        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["S3_SECRET_KEY"],
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}),
    )
    ensure_bucket(s3)
    for name in names:
        upload(s3, name, download(name))


if __name__ == "__main__":
    main(sys.argv[1:] or ["Leica-4", "JP2K-33003-1-v2"])
