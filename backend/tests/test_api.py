"""Tests der HTTP-Endpunkte gegen den S3-Testserver.

Für die Annotationen wird open_slide durch den Fake-Slide ersetzt, damit die
Tests keine echten DICOM-Dateien brauchen. Gespeichert wird aber wirklich in S3.
"""
import json

import pytest

from app import config, slides
from tests.fakes import leica_like


@pytest.fixture
def fake_slide(monkeypatch):
    """Jeder Slide-Name außer 'missing' liefert den Fake-Slide."""

    def open_slide(slide_id: str):
        if slide_id == "missing":
            raise slides.SlideNotFound(slide_id)
        return slides.DeepZoomSlide(leica_like())

    monkeypatch.setattr(slides, "open_slide", open_slide)


def annotation(annotation_id: str, label: str = "") -> dict:
    body = [{"type": "TextualBody", "purpose": "commenting", "value": label}] if label else []
    return {
        "id": annotation_id,
        "type": "Annotation",
        "body": body,
        "target": {
            "source": "s1",
            "selector": {"type": "FragmentSelector", "value": "xywh=pixel:10,20,300,400"},
        },
    }


# --- Slides -----------------------------------------------------------------

def test_list_slides_uses_folders_in_bucket(s3, client):
    for key in ["Leica-4/a.dcm", "Leica-4/DICOMDIR", "JP2K/b.dcm"]:
        s3.put_object(Bucket=config.S3_BUCKET, Key=key, Body=b"x")
    assert client.get("/slides").json() == ["JP2K", "Leica-4"]


def test_info_and_tile(s3, client, fake_slide):
    assert client.get("/slides/s1/info").json()["width"] == 23374

    response = client.get("/slides/s1/tiles/15/0_0.jpeg")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert "max-age" in response.headers["cache-control"]


def test_tile_outside_image_is_404(s3, client, fake_slide):
    assert client.get("/slides/s1/tiles/15/999_0.jpeg").status_code == 404


def test_unknown_slide_is_404(s3, client, fake_slide):
    assert client.get("/slides/missing/info").status_code == 404
    assert client.get("/slides/missing/annotations").status_code == 404


# --- Annotationen -----------------------------------------------------------

def test_annotation_lifecycle(s3, client, fake_slide):
    url = "/slides/s1/annotations"
    assert client.get(url).json() == []  # noch keine Datei -> leere Liste

    assert client.post(url, json=annotation("a1")).status_code == 201
    assert client.post(url, json=annotation("a2")).status_code == 201
    assert [a["id"] for a in client.get(url).json()] == ["a1", "a2"]

    assert client.put(f"{url}/a1", json=annotation("a1", "Tumor")).status_code == 200
    assert client.get(url).json()[0]["body"][0]["value"] == "Tumor"

    assert client.delete(f"{url}/a2").status_code == 204
    assert [a["id"] for a in client.get(url).json()] == ["a1"]


def test_annotations_are_stored_as_json_next_to_slide(s3, client, fake_slide):
    client.post("/slides/s1/annotations", json=annotation("a1", "Tumor"))
    stored = s3.get_object(Bucket=config.S3_BUCKET, Key="s1/annotations.json")["Body"].read()
    assert json.loads(stored)[0]["id"] == "a1"


def test_annotations_are_separate_per_slide(s3, client, fake_slide):
    client.post("/slides/s1/annotations", json=annotation("a1"))
    assert client.get("/slides/s2/annotations").json() == []


def test_post_without_id_is_rejected(s3, client, fake_slide):
    assert client.post("/slides/s1/annotations", json={"body": []}).status_code == 400


def test_put_with_mismatching_id_is_rejected(s3, client, fake_slide):
    client.post("/slides/s1/annotations", json=annotation("a1"))
    assert client.put("/slides/s1/annotations/a1", json=annotation("other")).status_code == 400


def test_update_or_delete_unknown_annotation_is_404(s3, client, fake_slide):
    assert client.put("/slides/s1/annotations/nope", json=annotation("nope")).status_code == 404
    assert client.delete("/slides/s1/annotations/nope").status_code == 404
