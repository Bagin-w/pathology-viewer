"""Ein nachgebauter WsiDicom-Slide für Tests, ganz ohne echte DICOM-Dateien.

DeepZoomSlide nutzt vom WsiDicom-Objekt nur size, levels, mpp und read_region.
Genau das bildet FakeWsi nach und merkt sich zusätzlich jeden read_region-Aufruf,
damit die Tests prüfen können, WAS gelesen wurde.
"""
from dataclasses import dataclass, field

from PIL import Image


@dataclass
class Size:
    width: int
    height: int


@dataclass
class Level:
    level: int  # wsidicom-Zählweise: 0 = volle Auflösung, 2 = 1/4, 4 = 1/16
    size: Size


@dataclass
class FakeWsi:
    size: Size
    levels: list[Level]
    mpp: Size | None = None
    reads: list[tuple] = field(default_factory=list)

    def read_region(self, location, level, size):
        self.reads.append((location, level, size))
        return Image.new("RGB", size, "white")


def leica_like() -> FakeWsi:
    """Wie Leica-4: 23374 x 22079 px, gespeichert in den Stufen 1x, 4x und 16x."""
    return FakeWsi(
        size=Size(23374, 22079),
        levels=[
            Level(0, Size(23374, 22079)),
            Level(2, Size(5843, 5519)),
            Level(4, Size(1460, 1379)),
        ],
        mpp=Size(1.05, 1.05),
    )
