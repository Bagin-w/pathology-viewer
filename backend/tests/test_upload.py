"""Tests für den Upload neuer Slides (POST /slides).

Die Dateien sind Mini-"DICOM"-Dateien (nur Vorspann + 'DICM'). Ob wsidicom sie
als Slide öffnen kann, wird hier durch einen Fake ersetzt, damit die Tests ohne
echte Slides auskommen. Der Upload nach S3 passiert aber wirklich.
"""
import io
import zipfile

import pytest

from app import config, slides

DICOM = b"\0" * 128 + b"DICM" + b"pixeldaten"


@pytest.fixture
def valid(monkeypatch):
    """wsidicom-Prüfung: alles ist ein gültiger Slide."""
    monkeypatch.setattr(slides, "open_slide", lambda slide_id: object())


@pytest.fixture
def invalid(monkeypatch):
    """wsidicom-Prüfung: nichts ist ein gültiger Slide."""

    def fail(slide_id):
        raise ValueError("keine Pyramide")

    monkeypatch.setattr(slides, "open_slide", fail)


def make_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def stored_keys(s3, prefix: str) -> list[str]:
    response = s3.list_objects_v2(Bucket=config.S3_BUCKET, Prefix=prefix)
    return sorted(obj["Key"] for obj in response.get("Contents", []))


def upload(client, name, files):
    return client.post("/slides", data={"name": name}, files=[("files", f) for f in files])


def test_upload_zip(s3, client, valid):
    archive = make_zip({
        "folder/level0.dcm": DICOM,
        "folder/level1": DICOM,  # ohne Endung -> bekommt .dcm
        "folder/DICOMDIR": DICOM,  # Inhaltsverzeichnis -> übersprungen
        "folder/readme.txt": b"kein DICOM",  # -> übersprungen
    })
    response = upload(client, "new-slide", [("slide.zip", archive)])

    assert response.status_code == 201
    assert response.json() == {"id": "new-slide", "files": 2}
    assert stored_keys(s3, "new-slide/") == ["new-slide/level0.dcm", "new-slide/level1.dcm"]


def test_upload_single_dcm_files(s3, client, valid):
    response = upload(client, "s2", [("a.dcm", DICOM), ("b.dcm", DICOM)])
    assert response.status_code == 201
    assert stored_keys(s3, "s2/") == ["s2/a.dcm", "s2/b.dcm"]


def test_new_slide_appears_in_list(s3, client, valid):
    upload(client, "s3-slide", [("a.dcm", DICOM)])
    assert "s3-slide" in client.get("/slides").json()


@pytest.mark.parametrize("name", ["", "../evil", "mit leerzeichen", "a/b", "x" * 65])
def test_invalid_name_is_rejected(s3, client, valid, name):
    assert upload(client, name, [("a.dcm", DICOM)]).status_code in (400, 422)


def test_existing_slide_is_rejected(s3, client, valid):
    upload(client, "dup", [("a.dcm", DICOM)])
    assert upload(client, "dup", [("b.dcm", DICOM)]).status_code == 409
    assert stored_keys(s3, "dup/") == ["dup/a.dcm"]  # nichts überschrieben


def test_upload_without_dicom_is_rejected(s3, client, valid):
    response = upload(client, "empty", [("notes.txt", b"hallo")])
    assert response.status_code == 400
    assert stored_keys(s3, "empty/") == []


def test_broken_zip_is_rejected(s3, client, valid):
    assert upload(client, "broken", [("x.zip", b"kein zip")]).status_code == 400


def test_invalid_slide_is_cleaned_up(s3, client, invalid):
    """DICOM-Dateien, aus denen wsidicom keinen Slide machen kann, werden wieder gelöscht."""
    response = upload(client, "bad", [("a.dcm", DICOM)])
    assert response.status_code == 400
    assert "WSI" in response.json()["detail"]
    assert stored_keys(s3, "bad/") == []
