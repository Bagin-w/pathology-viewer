"""Annotationen pro Slide, gespeichert als JSON-Datei in S3 neben dem Slide.

Format: W3C Web Annotation, so wie Annotorious sie im Frontend erzeugt.
Jede Annotation hat eine eindeutige "id"; das Backend prüft nur die,
den Rest (Form, Beschriftung) speichert es unverändert.
"""
import json
import threading
from typing import Any

from . import config
from .slides import fs

Annotation = dict[str, Any]

# Jede Änderung ist "lesen -> ändern -> schreiben". FastAPI bearbeitet Anfragen
# parallel in Threads; ohne Lock könnten sich zwei Änderungen gegenseitig überschreiben.
# (Schützt nur innerhalb dieses einen Backend-Prozesses, siehe Erklärung.)
_lock = threading.Lock()


class AnnotationNotFound(Exception):
    pass


def _path(slide_id: str) -> str:
    return f"{config.S3_BUCKET}/{slide_id}/annotations.json"


def load(slide_id: str) -> list[Annotation]:
    try:
        return json.loads(fs.cat_file(_path(slide_id)))
    except FileNotFoundError:
        return []  # noch keine Annotationen für diesen Slide


def _save(slide_id: str, annotations: list[Annotation]) -> None:
    fs.pipe_file(_path(slide_id), json.dumps(annotations, indent=2).encode("utf-8"))


def create(slide_id: str, annotation: Annotation) -> Annotation:
    with _lock:
        annotations = [a for a in load(slide_id) if a["id"] != annotation["id"]]
        annotations.append(annotation)
        _save(slide_id, annotations)
    return annotation


def update(slide_id: str, annotation_id: str, annotation: Annotation) -> Annotation:
    with _lock:
        annotations = load(slide_id)
        for i, existing in enumerate(annotations):
            if existing["id"] == annotation_id:
                annotations[i] = annotation
                _save(slide_id, annotations)
                return annotation
    raise AnnotationNotFound(annotation_id)


def delete(slide_id: str, annotation_id: str) -> None:
    with _lock:
        annotations = load(slide_id)
        remaining = [a for a in annotations if a["id"] != annotation_id]
        if len(remaining) == len(annotations):
            raise AnnotationNotFound(annotation_id)
        _save(slide_id, remaining)
