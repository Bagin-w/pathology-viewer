import OpenSeadragon from "openseadragon";

import { SlideInfo, tileUrl } from "./api";

// Erzeugt den Viewer einmal. Zoom, Pan, Navigator usw. bringt OpenSeadragon mit.
export function createViewer(element: HTMLElement): OpenSeadragon.Viewer {
  return OpenSeadragon({
    element,
    // Icons der Buttons (Zoom, Home, Vollbild). OpenSeadragon lädt sie als Bilder nach,
    // der Einfachheit halber vom CDN, passend zur installierten Version.
    prefixUrl: "https://cdn.jsdelivr.net/npm/openseadragon@6.1.1/build/openseadragon/images/",
    showNavigator: true, // Übersichtskarte unten rechts
    navigatorPosition: "BOTTOM_RIGHT",
    maxZoomPixelRatio: 2, // max. 2x über die volle Auflösung hinaus zoomen
    visibilityRatio: 1, // Bild kann nicht ganz aus dem Sichtfeld geschoben werden
    constrainDuringPan: true,
    gestureSettingsMouse: { clickToZoom: false }, // Klick bleibt frei für Annotationen
  });
}

// Öffnet einen Slide als eigene Kachelquelle ("custom tile source").
// OpenSeadragon rechnet die Stufen wie Deep Zoom: Stufe 0 = 1x1 px, jede
// weitere doppelt so groß, die höchste = volle Auflösung. Das passt 1:1 zum Backend.
export function openSlide(viewer: OpenSeadragon.Viewer, slideId: string, info: SlideInfo): void {
  viewer.open({
    tileSource: {
      width: info.width,
      height: info.height,
      tileSize: info.tileSize,
      tileOverlap: 0,
      minLevel: 0,
      maxLevel: info.levels - 1,
      getTileUrl: (level: number, x: number, y: number) => tileUrl(slideId, level, x, y),
    },
  });
}
