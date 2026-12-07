import {
  createOSDAnnotator,
  W3CImageFormat,
  type ImageAnnotation,
  type OpenSeadragonAnnotator,
  type W3CAnnotationBody,
} from "@annotorious/openseadragon";
import "@annotorious/openseadragon/annotorious-openseadragon.css";
import type OpenSeadragon from "openseadragon";

import * as api from "./api";
import type { Annotation } from "./api";

export type Tool = "move" | "rectangle" | "polygon";

// Verbindet Annotorious (Zeichnen im Viewer) mit dem Backend (Speichern).
// main.ts kümmert sich nur um die Anzeige, diese Klasse um die Logik.
export class AnnotationLayer {
  private annotator: OpenSeadragonAnnotator<ImageAnnotation, Annotation> | null = null;

  constructor(
    private viewer: OpenSeadragon.Viewer,
    private onChange: () => void, // Liste in der Seitenleiste neu zeichnen
    private onError: (message: string) => void,
  ) {}

  // Pro Slide ein neuer Annotator: Das W3C-Format schreibt den Slide als
  // "target.source" in jede Annotation, deshalb gehört der Slide zur Konfiguration.
  async open(slideId: string): Promise<void> {
    this.annotator?.destroy();

    const annotator = createOSDAnnotator<ImageAnnotation, Annotation>(this.viewer, {
      adapter: W3CImageFormat(slideId),
      drawingEnabled: false, // Start im Modus "Bewegen"
    });
    this.annotator = annotator;

    // Änderungen durch den Nutzer im Bild -> sofort ans Backend
    annotator.on("createAnnotation", (a) => this.sync(api.createAnnotation(slideId, a)));
    annotator.on("updateAnnotation", (a) => this.sync(api.updateAnnotation(slideId, a)));
    annotator.on("deleteAnnotation", (a) => this.sync(api.deleteAnnotation(slideId, a.id)));
    annotator.on("selectionChanged", () => this.onChange());

    const saved = await api.listAnnotations(slideId);
    // Wurde inzwischen schon ein anderer Slide geöffnet? Dann nichts mehr tun.
    if (this.annotator !== annotator) return;
    annotator.setAnnotations(saved);
    this.onChange();
  }

  setTool(tool: Tool): void {
    if (!this.annotator) return;
    // Auswahl aufheben: Sonst "verbraucht" der erste Klick beim Zeichnen nur das Abwählen
    this.annotator.cancelSelected();
    if (tool === "move") {
      this.annotator.setDrawingEnabled(false); // Maus verschiebt wieder das Bild
    } else {
      this.annotator.setDrawingTool(tool);
      // Rechteck: mit gedrückter Maus aufziehen. Polygon: Punkt für Punkt klicken,
      // zum Schließen wieder auf den ersten Punkt klicken.
      this.annotator.setDrawingMode(tool === "rectangle" ? "drag" : "click");
      this.annotator.setDrawingEnabled(true); // Maus zeichnet statt zu verschieben
    }
  }

  list(): Annotation[] {
    return this.annotator?.getAnnotations() ?? [];
  }

  isSelected(id: string): boolean {
    return this.annotator?.getSelected().some((a) => a.id === id) ?? false;
  }

  zoomTo(id: string): void {
    this.annotator?.setSelected(id);
    this.annotator?.fitBounds(id, { padding: 40 });
  }

  // Änderungen aus der Seitenleiste gehen auch über Annotorious. Das löst dieselben
  // Events aus wie eine Änderung im Bild, gespeichert wird also an genau einer Stelle (oben).
  setLabel(id: string, text: string): void {
    const annotation = this.annotator?.getAnnotationById(id);
    if (!this.annotator || !annotation) return;
    const others = toArray(annotation.body).filter((b) => b.purpose !== "commenting");
    const label: W3CAnnotationBody[] = text
      ? [{ type: "TextualBody", purpose: "commenting", value: text }]
      : [];
    const updated = { ...annotation, body: [...others, ...label] };
    this.annotator.updateAnnotation(updated); // -> Event "updateAnnotation"
  }

  remove(id: string): void {
    this.annotator?.removeAnnotation(id); // -> Event "deleteAnnotation"
  }

  private sync(request: Promise<void>): void {
    this.onChange();
    request.catch((error) => this.onError(`Speichern fehlgeschlagen: ${error}`));
  }
}

export function getLabel(annotation: Annotation): string {
  return toArray(annotation.body).find((b) => b.purpose === "commenting")?.value ?? "";
}

function toArray<T>(value: T | T[] | undefined): T[] {
  if (value === undefined) return [];
  return Array.isArray(value) ? value : [value];
}
