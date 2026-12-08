"""Neue Slides hochladen: ZIP-Archiv oder einzelne .dcm-Dateien -> S3.

Ablauf: Name prüfen -> DICOM-Dateien nach slides/<name>/ streamen ->
mit wsidicom testweise öffnen. Klappt das nicht, wird alles wieder gelöscht,
damit kein halber Slide im Bucket liegen bleibt.
"""
import re
import shutil
import zipfile
from pathlib import PurePath
from typing import BinaryIO

from . import config, slides
from .slides import fs

# Nur Zeichen, die in S3-Pfaden und URLs unproblematisch sind
NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class InvalidUpload(Exception):
    pass


class SlideExists(Exception):
    pass


def is_dicom(head: bytes) -> bool:
    """128 Byte Vorspann, dann 'DICM' (wie im Upload-Skript)."""
    return head[128:132] == b"DICM"


def add_slide(name: str, files: list[tuple[str, BinaryIO]]) -> int:
    """Legt einen Slide aus (Dateiname, Datei)-Paaren an. Gibt die Anzahl der Dateien zurück."""
    if not NAME_PATTERN.match(name):
        raise InvalidUpload("Name: nur Buchstaben, Ziffern, '.', '_' und '-' (max. 64 Zeichen)")
    if slides.slide_exists(name):
        raise SlideExists(name)

    if not fs.exists(config.S3_BUCKET):
        fs.mkdir(config.S3_BUCKET)

    stored = 0
    try:
        for filename, file in files:
            if filename.lower().endswith(".zip"):
                stored += _store_zip(name, file)
            else:
                stored += _store_file(name, filename, file)
        if stored == 0:
            raise InvalidUpload("Keine DICOM-Dateien gefunden")
        # Letzte Prüfung: Kann wsidicom daraus wirklich einen Slide öffnen?
        try:
            slides.open_slide(name)
        except Exception as error:
            raise InvalidUpload(f"Kein gültiger WSI-DICOM-Slide: {error}")
    except Exception:
        _delete_slide(name)  # aufräumen, egal was schiefging
        raise
    return stored


def _store_zip(name: str, file: BinaryIO) -> int:
    try:
        archive = zipfile.ZipFile(file)
    except zipfile.BadZipFile:
        raise InvalidUpload("ZIP-Datei ist beschädigt")
    stored = 0
    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            with archive.open(info) as entry:
                stored += _store_file(name, info.filename, entry)
    return stored


def _store_file(name: str, filename: str, file: BinaryIO) -> int:
    """Speichert eine Datei, wenn sie DICOM ist. DICOMDIR (Inhaltsverzeichnis) wird übersprungen."""
    basename = PurePath(filename.replace("\\", "/")).name
    if not basename or basename.upper() == "DICOMDIR":
        return 0
    head = file.read(132)
    if not is_dicom(head):
        return 0
    if not basename.lower().endswith(".dcm"):
        basename += ".dcm"  # das Backend öffnet nur *.dcm
    # Beim Schreiben braucht s3fs Blöcke von mind. 5 MB (S3-Multipart-Upload),
    # daher hier nicht die kleine Lese-Blockgröße aus config.S3_BLOCK_SIZE.
    with fs.open(f"{config.S3_BUCKET}/{name}/{basename}", "wb", block_size=8 * 1024 * 1024) as out:
        out.write(head)
        shutil.copyfileobj(file, out, length=1024 * 1024)  # in 1-MB-Stücken streamen
    return 1


def _delete_slide(name: str) -> None:
    prefix = f"{config.S3_BUCKET}/{name}"
    if fs.exists(prefix):
        fs.rm(prefix, recursive=True)
    fs.invalidate_cache()
