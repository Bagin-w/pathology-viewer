import type { W3CImageAnnotation } from "@annotorious/openseadragon";

// Alle Anfragen an das Backend an einer Stelle. Der Vite-Proxy leitet /api weiter.
const API = "/api";

// Entspricht der Antwort von GET /slides/{id}/info im Backend
export interface SlideInfo {
  width: number;
  height: number;
  tileSize: number;
  levels: number;
  mpp: { x: number; y: number } | null;
}

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(API + path);
  if (!response.ok) {
    throw new Error(`${path}: ${response.status} ${response.statusText}`);
  }
  return response.json() as Promise<T>;
}

export function listSlides(): Promise<string[]> {
  return getJson<string[]>("/slides");
}

export function getSlideInfo(slideId: string): Promise<SlideInfo> {
  return getJson<SlideInfo>(`/slides/${encodeURIComponent(slideId)}/info`);
}

export function tileUrl(slideId: string, level: number, x: number, y: number): string {
  return `${API}/slides/${encodeURIComponent(slideId)}/tiles/${level}/${x}_${y}.jpeg`;
}

// --- Annotationen (W3C Web Annotation, wie Annotorious sie liefert) ---------

export type Annotation = W3CImageAnnotation;

function annotationsUrl(slideId: string, annotationId?: string): string {
  const base = `${API}/slides/${encodeURIComponent(slideId)}/annotations`;
  return annotationId ? `${base}/${encodeURIComponent(annotationId)}` : base;
}

async function send(method: string, url: string, body?: unknown): Promise<void> {
  const response = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    throw new Error(`${method} ${url}: ${response.status} ${response.statusText}`);
  }
}

export function listAnnotations(slideId: string): Promise<Annotation[]> {
  return getJson<Annotation[]>(`/slides/${encodeURIComponent(slideId)}/annotations`);
}

export function createAnnotation(slideId: string, annotation: Annotation): Promise<void> {
  return send("POST", annotationsUrl(slideId), annotation);
}

export function updateAnnotation(slideId: string, annotation: Annotation): Promise<void> {
  return send("PUT", annotationsUrl(slideId, annotation.id), annotation);
}

export function deleteAnnotation(slideId: string, annotationId: string): Promise<void> {
  return send("DELETE", annotationsUrl(slideId, annotationId));
}

// --- Neuen Slide hochladen ----------------------------------------------------

// fetch() kann keinen Upload-Fortschritt melden, XMLHttpRequest schon.
// Für Dateien mit mehreren 100 MB ist eine Fortschrittsanzeige wichtig.
export function uploadSlide(
  name: string,
  files: File[],
  onProgress: (fraction: number) => void,
): Promise<void> {
  const form = new FormData(); // multipart/form-data, wie bei einem HTML-Formular
  form.append("name", name);
  for (const file of files) form.append("files", file);

  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `${API}/slides`);
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    request.onload = () => {
      if (request.status >= 200 && request.status < 300) resolve();
      else reject(new Error(errorDetail(request.responseText) ?? `Fehler ${request.status}`));
    };
    request.onerror = () => reject(new Error("Backend nicht erreichbar"));
    request.send(form);
  });
}

// FastAPI schickt Fehler als {"detail": "..."}; die Meldung zeigen wir direkt an
function errorDetail(responseText: string): string | undefined {
  try {
    const detail = JSON.parse(responseText).detail;
    return typeof detail === "string" ? detail : JSON.stringify(detail);
  } catch {
    return undefined;
  }
}
