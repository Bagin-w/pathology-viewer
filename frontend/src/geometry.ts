// Flächen von Annotationen. Reine Rechnung ohne Annotorious und DOM,
// damit sie sich mit Vitest ohne Browser testen lässt (wie scale.ts).
import type { W3CImageAnnotation } from "@annotorious/openseadragon";

type Point = [number, number];

// Gaußsche Trapezformel (Shoelace): Fläche eines nicht überkreuzten Vielecks
// aus seinen Eckpunkten. Für jede Kante (x1,y1)->(x2,y2) wird x1*y2 - x2*y1 summiert;
// die halbe Summe ist die Fläche (Vorzeichen hängt nur von der Umlaufrichtung ab).
export function polygonArea(points: Point[]): number {
  let sum = 0;
  points.forEach(([x1, y1], i) => {
    const [x2, y2] = points[(i + 1) % points.length]; // letzter Punkt -> zurück zum ersten
    sum += x1 * y2 - x2 * y1;
  });
  return Math.abs(sum) / 2;
}

// Fläche einer Annotation in Bild-Pixeln² (volle Auflösung), null bei unbekannter Form.
// Annotorious speichert im W3C-Format:
//   Rechteck: FragmentSelector  "xywh=pixel:x,y,breite,höhe"
//   Polygon:  SvgSelector       "<svg><polygon points="x,y x,y …" /></svg>"
export function pixelArea(annotation: W3CImageAnnotation): number | null {
  const target = Array.isArray(annotation.target) ? annotation.target[0] : annotation.target;
  if (!target || typeof target === "string") return null; // Ziel ohne Form (nur Bild-URL)
  const selector = Array.isArray(target.selector) ? target.selector[0] : target.selector;
  const value: string = selector?.value ?? "";

  if (selector?.type === "FragmentSelector") {
    const [, , width, height] = value.replace(/^xywh=(pixel:)?/, "").split(",").map(Number);
    return width * height;
  }
  const points = value.match(/<polygon points=["']([^"']*)/)?.[1];
  if (selector?.type === "SvgSelector" && points) {
    return polygonArea(points.trim().split(/\s+/).map((p: string) => p.split(",").map(Number) as Point));
  }
  return null;
}

// Pixel² -> µm²: Ein Pixel ist mpp.x × mpp.y Mikrometer groß
export function areaUm2(annotation: W3CImageAnnotation, mpp: { x: number; y: number }): number | null {
  const pixels = pixelArea(annotation);
  return pixels === null ? null : pixels * mpp.x * mpp.y;
}

// Unter 1 mm² in µm², darüber in mm² (1 mm² = 1.000.000 µm²), deutsches Zahlenformat
export function formatArea(um2: number): string {
  if (um2 >= 1_000_000) {
    return `${(um2 / 1_000_000).toLocaleString("de-DE", { maximumSignificantDigits: 3 })} mm²`;
  }
  // Große µm²-Werte ganzzahlig, kleine mit bis zu 3 gültigen Stellen
  const options = um2 >= 100 ? { maximumFractionDigits: 0 } : { maximumSignificantDigits: 3 };
  return `${um2.toLocaleString("de-DE", options)} µm²`;
}
