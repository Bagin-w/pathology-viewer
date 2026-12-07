"""Unit-Tests für die Umrechnung DICOM-Pyramide -> Deep-Zoom-Kacheln."""
import io

import pytest
from PIL import Image

from app.slides import DeepZoomSlide, TileOutOfRange
from tests.fakes import leica_like


@pytest.fixture
def slide():
    return DeepZoomSlide(leica_like(), tile_size=256)


def tile_size_of(jpeg: bytes) -> tuple[int, int]:
    return Image.open(io.BytesIO(jpeg)).size


def test_levels(slide):
    # 2^15 = 32768 >= 23374 -> Stufen 0..15, Stufe 0 ist 1x1 Pixel
    assert slide.max_level == 15
    assert slide.level_size(0) == (1, 1)
    assert slide.level_size(15) == (23374, 22079)
    assert slide.level_size(14) == (11687, 11040)  # aufgerundet halbiert


def test_info(slide):
    info = slide.info()
    assert info["levels"] == 16
    assert info["tileSize"] == 256
    assert info["mpp"] == {"x": 1.05, "y": 1.05}


def test_normal_tile_is_full_size(slide):
    assert tile_size_of(slide.tile_jpeg(15, 0, 0)) == (256, 256)


def test_edge_tile_is_cut_to_image(slide):
    # Letzte Spalte/Zeile auf voller Auflösung: 23374 = 91*256 + 78, 22079 = 86*256 + 63
    assert tile_size_of(slide.tile_jpeg(15, 91, 86)) == (78, 63)


@pytest.mark.parametrize(
    "dz_level, col, row",
    [(15, 92, 0), (15, 0, 87), (15, -1, 0), (16, 0, 0), (-1, 0, 0), (0, 1, 0)],
)
def test_tile_outside_image_is_rejected(slide, dz_level, col, row):
    with pytest.raises(TileOutOfRange):
        slide.tile_jpeg(dz_level, col, row)


@pytest.mark.parametrize(
    "dz_level, expected_wsi_level",
    [
        (15, 0),  # volle Auflösung -> Stufe 0
        (14, 0),  # 1/2 gibt es nicht gespeichert -> aus der genaueren Stufe 0
        (13, 2),  # 1/4 -> gespeicherte Stufe 2
        (12, 2),  # 1/8 -> aus Stufe 2 herunterrechnen
        (11, 4),  # 1/16 -> Stufe 4
        (0, 4),  # ganz klein -> gröbste vorhandene Stufe
    ],
)
def test_reads_from_best_stored_level(slide, dz_level, expected_wsi_level):
    slide.tile_jpeg(dz_level, 0, 0)
    _, wsi_level, _ = slide.wsi.reads[-1]
    assert wsi_level == expected_wsi_level


def test_read_never_leaves_stored_level(slide):
    """Jeder Lesezugriff muss innerhalb der gewählten Stufe liegen (sonst Fehler in wsidicom)."""
    sizes = {lvl.level: lvl.size for lvl in slide.wsi.levels}
    for dz_level in range(slide.max_level + 1):
        w, h = slide.level_size(dz_level)
        last_col, last_row = (w - 1) // 256, (h - 1) // 256
        slide.tile_jpeg(dz_level, last_col, last_row)
        (x, y), wsi_level, (rw, rh) = slide.wsi.reads[-1]
        assert x + rw <= sizes[wsi_level].width
        assert y + rh <= sizes[wsi_level].height
