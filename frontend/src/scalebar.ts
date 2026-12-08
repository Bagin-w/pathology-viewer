import OpenSeadragon from "openseadragon";

import { scaleBarSize } from "./scale";

// Maßstabsbalken unten links. Wird bei jeder Änderung von Zoom oder Ausschnitt
// neu berechnet. Ohne mpp (Slide ohne Pixelgröße) bleibt er ausgeblendet.
export class ScaleBar {
  private element = document.createElement("div");
  private mpp: number | null = null;

  constructor(private viewer: OpenSeadragon.Viewer) {
    this.element.className = "scale-bar";
    this.element.hidden = true;
    // Als OpenSeadragon-Control eingehängt: liegt über dem Bild, wandert aber nicht mit
    viewer.addControl(this.element, { anchor: OpenSeadragon.ControlAnchor.BOTTOM_LEFT, autoFade: false });
    viewer.addHandler("update-viewport", () => this.update());
  }

  // mpp = Mikrometer pro Bild-Pixel in voller Auflösung (aus /info)
  setMpp(mpp: number | null): void {
    this.mpp = mpp;
    this.update();
  }

  private update(): void {
    const image = this.viewer.world.getItemAt(0);
    if (!this.mpp || !image) {
      this.element.hidden = true;
      return;
    }
    // Wie viele Bildschirm-Pixel ein Bild-Pixel gerade groß ist (1 = 100 %, 0.01 = 1 %)
    const imageZoom = image.viewportToImageZoom(this.viewer.viewport.getZoom(true));
    const size = scaleBarSize(this.mpp / imageZoom);
    this.element.hidden = false;
    this.element.style.width = `${size.widthPx}px`;
    this.element.textContent = size.label;
  }
}
