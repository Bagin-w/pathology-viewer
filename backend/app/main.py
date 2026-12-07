"""HTTP-Schnittstelle des Pathology Viewers."""
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import annotations, ingest, slides

app = FastAPI(title="Pathology Viewer API")

# Das Frontend (Vite-Dev-Server) läuft auf einem anderen Port und darf zugreifen
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


# Die Endpunkte sind bewusst "def" statt "async def": wsidicom und s3fs lesen
# blockierend, FastAPI führt solche Funktionen deshalb in einem Thread-Pool aus.
@app.get("/slides")
def get_slides() -> list[str]:
    return slides.list_slides()


@app.post("/slides", status_code=201)
def upload_slide(name: str = Form(...), files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Neuen Slide hochladen: ein ZIP-Archiv oder mehrere .dcm-Dateien."""
    try:
        count = ingest.add_slide(name, [(f.filename or "", f.file) for f in files])
    except ingest.SlideExists:
        raise HTTPException(409, f"Slide '{name}' existiert bereits")
    except ingest.InvalidUpload as error:
        raise HTTPException(400, str(error))
    return {"id": name, "files": count}


@app.get("/slides/{slide_id}/info")
def get_info(slide_id: str) -> dict:
    return _slide(slide_id).info()


@app.get("/slides/{slide_id}/tiles/{level}/{col}_{row}.jpeg")
def get_tile(slide_id: str, level: int, col: int, row: int) -> Response:
    try:
        data = _slide(slide_id).tile_jpeg(level, col, row)
    except slides.TileOutOfRange:
        raise HTTPException(404, "Kachel außerhalb des Bildes")
    # Kacheln ändern sich nie, der Browser darf sie lange zwischenspeichern
    return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


# --- Annotationen -----------------------------------------------------------

@app.get("/slides/{slide_id}/annotations")
def get_annotations(slide_id: str) -> list[dict[str, Any]]:
    _slide(slide_id)  # 404, falls es den Slide nicht gibt
    return annotations.load(slide_id)


@app.post("/slides/{slide_id}/annotations", status_code=201)
def create_annotation(slide_id: str, annotation: dict[str, Any] = Body(...)) -> dict[str, Any]:
    _slide(slide_id)
    _require_id(annotation)
    return annotations.create(slide_id, annotation)


@app.put("/slides/{slide_id}/annotations/{annotation_id}")
def update_annotation(
    slide_id: str, annotation_id: str, annotation: dict[str, Any] = Body(...)
) -> dict[str, Any]:
    _slide(slide_id)
    if annotation.get("id") != annotation_id:
        raise HTTPException(400, "id in URL und Body stimmen nicht überein")
    try:
        return annotations.update(slide_id, annotation_id, annotation)
    except annotations.AnnotationNotFound:
        raise HTTPException(404, f"Annotation '{annotation_id}' nicht gefunden")


@app.delete("/slides/{slide_id}/annotations/{annotation_id}", status_code=204)
def delete_annotation(slide_id: str, annotation_id: str) -> Response:
    _slide(slide_id)
    try:
        annotations.delete(slide_id, annotation_id)
    except annotations.AnnotationNotFound:
        raise HTTPException(404, f"Annotation '{annotation_id}' nicht gefunden")
    return Response(status_code=204)


# --- Hilfsfunktionen --------------------------------------------------------

def _slide(slide_id: str) -> slides.DeepZoomSlide:
    try:
        return slides.open_slide(slide_id)
    except slides.SlideNotFound:
        raise HTTPException(404, f"Slide '{slide_id}' nicht gefunden")


def _require_id(annotation: dict[str, Any]) -> None:
    if not isinstance(annotation.get("id"), str) or not annotation["id"]:
        raise HTTPException(400, "Annotation braucht eine 'id'")
