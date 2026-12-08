// Rechnung für den Maßstabsbalken. Eigene Datei ohne OpenSeadragon und DOM,
// damit sie sich mit Vitest einfach (ohne Browser) testen lässt.

export interface ScaleBarSize {
  lengthUm: number; // dargestellte Länge in Mikrometern, immer eine "runde" Zahl
  widthPx: number; // Breite des Balkens auf dem Bildschirm
  label: string; // z. B. "200 µm" oder "1 mm"
}

// Sucht die größte runde Länge (1, 2, 5, 10, 20, 50 … µm), deren Balken
// höchstens maxWidthPx breit ist. umPerPixel = Mikrometer pro Bildschirm-Pixel.
export function scaleBarSize(umPerPixel: number, maxWidthPx = 150): ScaleBarSize {
  const maxUm = umPerPixel * maxWidthPx;
  const power = 10 ** Math.floor(Math.log10(maxUm)); // z. B. 100 bei maxUm = 375
  const step = [5, 2, 1].find((f) => f * power <= maxUm)!; // 375 -> 2 (200 µm)
  // toPrecision gegen Rundungsfehler wie 0.30000000000000004
  const lengthUm = Number((step * power).toPrecision(1));
  return { lengthUm, widthPx: lengthUm / umPerPixel, label: formatLength(lengthUm) };
}

// Ab 1000 µm in Millimetern, deutsches Zahlenformat (0,5 µm)
export function formatLength(um: number): string {
  return um >= 1000 ? `${(um / 1000).toLocaleString("de-DE")} mm` : `${um.toLocaleString("de-DE")} µm`;
}
