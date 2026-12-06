"""HTTP-Schnittstelle des Pathology Viewers."""
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware

from . import slides

app = FastAPI(title="Pathology Viewer API")

# Das Frontend (Vite-Dev-Server) läuft auf einem anderen Port und darf zugreifen
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


# Die Endpunkte sind bewusst "def" statt "async def": wsidicom liest blockierend,
# FastAPI führt solche Funktionen deshalb in einem Thread-Pool aus.
@app.get("/slides")
def get_slides() -> list[str]:
    return slides.list_slides()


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


def _slide(slide_id: str) -> slides.DeepZoomSlide:
    try:
        return slides.open_slide(slide_id)
    except slides.SlideNotFound:
        raise HTTPException(404, f"Slide '{slide_id}' nicht gefunden")
