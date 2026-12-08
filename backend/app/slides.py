"""Slides aus S3 lesen und als Deep-Zoom-Kacheln ausgeben."""
import io
import math
from functools import lru_cache

import s3fs
from PIL import Image
from wsidicom import WsiDicom

from . import config

# Ein S3-Dateisystem für alle Zugriffe. s3fs liest Dateien lazy:
# Beim Lesen werden nur Byte-Bereiche geholt (HTTP Range Requests), jeweils ein Block
# von S3_BLOCK_SIZE ab der gelesenen Stelle. Dieselben Optionen bekommt auch wsidicom.
_S3_OPTIONS = {
    "key": config.S3_ACCESS_KEY,
    "secret": config.S3_SECRET_KEY,
    "client_kwargs": {"endpoint_url": config.S3_ENDPOINT},
    "default_block_size": config.S3_BLOCK_SIZE,
}
fs = s3fs.S3FileSystem(**_S3_OPTIONS)


class SlideNotFound(Exception):
    pass


class TileOutOfRange(Exception):
    pass


def list_slides() -> list[str]:
    # Jeder 'Ordner' im Bucket ist ein Slide.
    entries = fs.ls(config.S3_BUCKET, detail=True, refresh=True)
    return sorted(e["name"].split("/")[-1] for e in entries if e["type"] == "directory")


def slide_exists(slide_id: str) -> bool:
    try:
        return bool(fs.ls(f"{config.S3_BUCKET}/{slide_id}", refresh=True))
    except FileNotFoundError:
        return False


@lru_cache(maxsize=8)
def open_slide(slide_id: str) -> "DeepZoomSlide":
    # Öffnet einen Slide einmal und hält ihn im Speicher (max. 8 Slides).
    prefix = f"{config.S3_BUCKET}/{slide_id}"
    try:
        paths = fs.ls(prefix, refresh=True)
    except FileNotFoundError:
        raise SlideNotFound(slide_id)
    # Nur die Bilddateien, DICOMDIR (Inhaltsverzeichnis) wird übersprungen
    files = [f"s3://{p}" for p in paths if p.endswith(".dcm")]
    if not files:
        raise SlideNotFound(slide_id)
    wsi = WsiDicom.open(files, file_options=_S3_OPTIONS)
    return DeepZoomSlide(wsi)


class DeepZoomSlide:
    """
    Rechnet die DICOM-Pyramide auf das Deep-Zoom-Raster um.

    Deep Zoom: Stufe 0 ist 1x1 Pixel, jede weitere Stufe ist doppelt so groß,
    die höchste Stufe hat die volle Auflösung. Jede Stufe ist in Kacheln von
    TILE_SIZE x TILE_SIZE Pixeln zerlegt.
    """

    def __init__(self, wsi: WsiDicom, tile_size: int = config.TILE_SIZE):
        self.wsi = wsi
        self.tile_size = tile_size
        self.width = wsi.size.width
        self.height = wsi.size.height
        self.max_level = math.ceil(math.log2(max(self.width, self.height)))

    def level_size(self, dz_level: int) -> tuple[int, int]:
        """Bildgröße auf einer Deep-Zoom-Stufe."""
        factor = 2 ** (self.max_level - dz_level)
        return math.ceil(self.width / factor), math.ceil(self.height / factor)

    def _best_level(self, factor: int):
        """Gespeicherte Stufe mit der größten Verkleinerung <= factor."""
        candidates = [lvl for lvl in self.wsi.levels if self.width / lvl.size.width <= factor * 1.01]
        return max(candidates, key=lambda lvl: lvl.level)

    def info(self) -> dict:
        mpp = self.wsi.mpp
        return {
            "width": self.width,
            "height": self.height,
            "tileSize": self.tile_size,
            "levels": self.max_level + 1,
            # Mikrometer pro Pixel in voller Auflösung, für Maßstab und Messungen
            "mpp": {"x": mpp.width, "y": mpp.height} if mpp else None,
        }

    def tile_jpeg(self, dz_level: int, col: int, row: int) -> bytes:
        if not 0 <= dz_level <= self.max_level:
            raise TileOutOfRange()
        level_w, level_h = self.level_size(dz_level)
        x, y = col * self.tile_size, row * self.tile_size
        if col < 0 or row < 0 or x >= level_w or y >= level_h:
            raise TileOutOfRange()
        # Randkacheln sind kleiner als TILE_SIZE
        w = min(self.tile_size, level_w - x)
        h = min(self.tile_size, level_h - y)

        # 1. Kachel in Koordinaten der vollen Auflösung umrechnen
        factor = 2 ** (self.max_level - dz_level)
        base_x, base_y = x * factor, y * factor
        base_w = min(w * factor, self.width - base_x)
        base_h = min(h * factor, self.height - base_y)

        # 2. Die gespeicherte DICOM-Stufe wählen, die gerade noch genau genug ist
        #    (größte Verkleinerung, die nicht stärker ist als die gewünschte)
        level = self._best_level(factor)
        ds_x = self.width / level.size.width
        ds_y = self.height / level.size.height

        # 3. Ausschnitt auf dieser Stufe lesen (am Stufenrand abschneiden)
        lx, ly = int(base_x / ds_x), int(base_y / ds_y)
        lw = max(1, min(math.ceil(base_w / ds_x), level.size.width - lx))
        lh = max(1, min(math.ceil(base_h / ds_y), level.size.height - ly))
        region = self.wsi.read_region((lx, ly), level.level, (lw, lh))

        # 4. Auf Kachelgröße verkleinern, falls die Stufe nicht genau passt
        image = region if region.size == (w, h) else region.resize((w, h), Image.LANCZOS)

        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="JPEG", quality=config.JPEG_QUALITY)
        return buffer.getvalue()
