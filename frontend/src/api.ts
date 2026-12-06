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
