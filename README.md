# Pathology Viewer

Webbasierter Viewer für DICOM-Whole-Slide-Images (WSI). Die Slides liegen in einem
S3-kompatiblen Objektspeicher; der Viewer unterstützt Zoom, Pan, Übersichtskarte, Maßstabsbalken und
Annotationen (Rechteck, Polygon, mit Beschriftung und Flächenangabe).

Testdaten: [OpenSlide DICOM-Testdaten](https://openslide.cs.cmu.edu/download/openslide-testdata/DICOM/)
(`Leica-4`, JPEG, sparse gekachelt; `JP2K-33003-1-v2`, JPEG 2000).

## Architektur

Die Anwendung besteht aus drei Teilen, die nacheinander angesprochen werden:

1. **Frontend** (TypeScript, Vite, OpenSeadragon, Annotorious, Port 5173)
  - zeigt die Slide-Liste und den Viewer mit Zoom, Pan, Übersichtskarte und Maßstabsbalken
  - zeichnet Annotationen und schickt Änderungen ans Backend
  - lädt neue Slides (ZIP oder .dcm-Dateien) mit Fortschrittsanzeige hoch
  - alle Anfragen gehen an `/api/...`, der Vite-Dev-Server leitet sie an das Backend weiter
2. **Backend** (Python, FastAPI, wsidicom, s3fs, Pillow, Port 8000)
  - listet die Slides und liefert deren Metadaten
  - rechnet die DICOM-Bildpyramide in Deep-Zoom-Kacheln (JPEG, 256 × 256 px) um
  - liest dafür per HTTP Range Requests nur Teile der Dateien aus S3 (in 4-MB-Blöcken)
  - speichert und lädt Annotationen
  - nimmt neue Slides entgegen, prüft sie und legt sie in S3 ab
3. **S3-Speicher** (RustFS in Docker, API auf Port 9000, Web-Konsole auf Port 9001)
  - Bucket `slides`, darin ein Ordner pro Slide:
    - `<slide>/*.dcm`: die DICOM-Dateien, eine pro Bildstufe
    - `<slide>/annotations.json`: die Annotationen dieses Slides

### API

| Methode | Pfad | Beschreibung |
|---|---|---|
| GET | `/slides` | Liste der Slides (= Ordner im Bucket) |
| POST | `/slides` | Neuen Slide hochladen (Formular: `name` + ZIP oder .dcm-Dateien) |
| GET | `/slides/{id}/info` | Breite, Höhe, Kachelgröße, Anzahl Stufen, µm/Pixel |
| GET | `/slides/{id}/tiles/{level}/{x}_{y}.jpeg` | Eine Deep-Zoom-Kachel (256 × 256 px) |
| GET | `/slides/{id}/annotations` | Alle Annotationen eines Slides |
| POST | `/slides/{id}/annotations` | Annotation anlegen |
| PUT | `/slides/{id}/annotations/{annId}` | Annotation ändern |
| DELETE | `/slides/{id}/annotations/{annId}` | Annotation löschen |

Interaktive Doku bei laufendem Backend: http://localhost:8000/docs

## Starten

Voraussetzungen: Docker, Python ≥ 3.11, Node.js ≥ 20.

Schnellster Startweg, über Docker Skript
```bash
# Führt unten aufgeführte Schritte durch.
cp .env.example .env
docker compose up --build    # → http://localhost:8080
```
Mit Docker laufen: Viewer auf http://localhost:8080, API-Doku auf http://localhost:8000/docs,
S3-Konsole auf http://localhost:9001.


Start ohne automatisches Docker Skript:
```bash 
# 1. Zugangsdaten anlegen (Werte nach Belieben ändern)
cp .env.example .env

# 2. S3-Speicher starten  (Web-Konsole: http://localhost:9001)
docker compose up -d s3           # nur S3, Backend und Frontend laufen hier lokal

# 3. Python-Umgebung und Testdaten
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r scripts/requirements.txt -r backend/requirements.txt
python scripts/upload_testdata.py # lädt 2 Slides (~140 MB) herunter und nach S3 hoch

# 4. Backend  (eigenes Terminal)
cd backend
uvicorn app.main:app --reload

# 5. Frontend  (eigenes Terminal)
cd frontend
npm install
npm run dev                       # → http://localhost:5173

# Tests (Backend, ohne Docker)
pip install -r backend/requirements-dev.txt
cd backend && pytest

# Tests (Frontend: Maßstabsbalken und Flächen)
cd frontend && npm test
```

Bedienung: 
- Mausrad = Zoom, 
- Ziehen = Verschieben. 
- **Maßstabsbalken** unten links: passt sich beim Zoomen an (z. B. 200 µm, 1 mm).
- **Rechteck**: mit gedrückter Maus aufziehen. 
- **Polygon**: Punkte anklicken, zum Schließen erneut auf den ersten Punkt.
- **Bewegen**: Annotation anklicken, um sie zu verschieben oder zu ändern.
- [Beschriftung in der Seitenleiste eintippen und mit Enter bestätigen.]
- Unter jeder Annotation steht ihre **Fläche** (µm², ab 1 mm² in mm²).
- **Slide hinzufügen**: in der Seitenleiste ZIP-Archiv oder .dcm-Dateien wählen, Namen prüfen, „Hochladen“.

### Weitere Slides hinzufügen

- **Im Viewer:** über „Slide hinzufügen“ (siehe oben). Das Backend prüft die Dateien und
  öffnet den Slide anschließend direkt.
- **Per Skript** mit Namen von der OpenSlide-Seite (ZIP-Name ohne `.zip`):
  ```bash
  python scripts/upload_testdata.py Hamamatsu-2 CMU-1-JP2K-33005-v2
  # oder mit Docker:
  docker compose run --rm testdata python scripts/upload_testdata.py Hamamatsu-2
  ```
- **Über die S3-Konsole** (http://localhost:9001): im Bucket `slides` einen Ordner anlegen
  und die entpackten .dcm-Dateien hineinziehen.

Unterstützt werden nur DICOM-WSI. Andere Formate (SVS, NDPI, MRXS …) müssten vorher z. B.
mit `wsidicomizer` nach DICOM umgewandelt werden.

## Projektstruktur

```
docker-compose.yml        Alle Dienste: S3 (RustFS), Testdaten, Backend, Frontend
.env.example              Vorlage für Zugangsdaten (.env wird nicht committet)
scripts/
  upload_testdata.py      Testdaten herunterladen und nach S3 hochladen
  Dockerfile              Einmal-Container für den Testdaten-Upload
backend/app/
  config.py               Einstellungen aus .env
  slides.py               S3-Zugriff, wsidicom, Umrechnung auf Deep-Zoom-Kacheln
  annotations.py          Annotationen als JSON in S3
  ingest.py               Upload neuer Slides: prüfen, nach S3 streamen, aufräumen
  main.py                 HTTP-Endpunkte
backend/tests/            pytest: Kachel-Berechnung, API, Upload
backend/Dockerfile        Backend-Image (Python + uvicorn)
frontend/src/
  api.ts                  Alle Aufrufe ans Backend, Typen
  viewer.ts               OpenSeadragon-Einrichtung, eigene Kachelquelle
  scale.ts                Rechnung für den Maßstabsbalken (runde Länge, µm/mm), mit Vitest getestet
  scalebar.ts             Maßstabsbalken im Viewer
  geometry.ts             Fläche von Rechteck/Polygon (Shoelace-Formel), mit Vitest getestet
  annotations.ts          Annotorious mit Backend verbinden
  main.ts                 Seitenleiste, Werkzeuge, Upload-Formular, Ablauf
frontend/nginx.conf       Auslieferung und /api-Weiterleitung im Container
frontend/Dockerfile       Zweistufig: mit Node bauen, mit nginx ausliefern
```

## Entscheidungen

**S3 lesen mit Range Requests.** wsidicom öffnet die DICOM-Dateien über s3fs direkt in S3
und liest nur die Bytes, die für eine Kachel nötig sind (Offset-Tabellen + einzelne Frames).
Ein Slide kann mehrere GB groß sein, eine Kachel braucht nur wenige KB. Geöffnete Slides
werden im Backend gecacht (`lru_cache`, max. 8), damit die Metadaten nicht bei jeder Kachel
neu gelesen werden.

**Blockgröße beim Lesen aus S3: 4 MB (nachgemessen).** s3fs holt bei jedem Lesezugriff
nicht nur die angefragten Bytes, sondern einen ganzen Block ab dieser Stelle und puffert
ihn. Der s3fs-Standard sind 50 MB: Damit landen die Test-Slides beim Öffnen praktisch
komplett im Speicher. Gemessen gegen einen lokalen S3-Testserver (übertragene Daten):

| Blockgröße | JP2K: Öffnen | JP2K: erste Kachel | Leica-4: Öffnen | Leica-4: erste Kachel |
|---|---|---|---|---|
| 50 MB (Standard) | 61 MB | 0,2 MB | 97 MB | 16 MB (1 Anfrage) |
| 4 MB (gewählt) | 12 MB | 0,2 MB | 26 MB | 57 MB (14 Anfragen) |
| 1 MB | 6 MB | 0,2 MB | 8 MB | 56 MB (52 Anfragen) |

Weitere Kacheln kosten danach jeweils 0 bis wenige MB. Wie gut Range Requests helfen,
hängt auch von der Datei ab: JP2K-33003-1-v2 hat eine Offset-Tabelle, wsidicom springt direkt
zur Kachel. Leica-4 hat keine; bei der ersten Kachel einer Stufe muss wsidicom die Datei
einmal durchlaufen, um die Positionen der Kacheln zu finden. Kleine Blöcke bedeuten wenig
Daten, aber viele Anfragen (bei echtem S3 je ~20–50 ms); 4 MB ist der Kompromiss.
Einstellbar über `S3_BLOCK_SIZE_MB`.

**RustFS statt MinIO.** Die Docker-Images der MinIO Community Edition werden nicht mehr
öffentlich bereitgestellt. Das Backend spricht ausschließlich S3 (`boto3`/`s3fs` mit
`S3_ENDPOINT`), der Speicher ist daher austauschbar (AWS S3, RustFS, SeaweedFS, Garage …).

**Deep-Zoom-Kacheln neu berechnen statt Originalkacheln durchreichen.** OpenSeadragon
erwartet Stufen, die sich jeweils um Faktor 2 unterscheiden; die DICOM-Pyramiden springen
oft um Faktor 4 (z. B. Leica-4: 1×, 4×, 16×) und haben eigene Kachelgrößen. Das Backend
wählt pro Kachel die gespeicherte Stufe, die gerade noch genau genug ist, liest den
Ausschnitt und skaliert ihn auf 256 × 256 px. Vorteile: Standardformat für OpenSeadragon,
JPEG und JPEG 2000 werden gleich behandelt (Browser können JPEG 2000 nicht anzeigen).
Nachteil: CPU-Last pro Kachel. Ausbaustufe: Originalkacheln durchreichen, wo sie ins Raster
passen, und nur sonst neu berechnen.

**Sparse gekachelte Slides.** Fehlende Kacheln (z. B. Bereiche ohne Gewebe bei Leica-4)
füllt wsidicom mit einer leeren Kachel; das Frontend muss nichts Besonderes tun.

**Synchrone Endpunkte.** wsidicom und s3fs lesen blockierend. Die Endpunkte sind deshalb
`def` statt `async def`; FastAPI führt sie in einem Thread-Pool aus.

**Annotationen als W3C Web Annotation, gespeichert als JSON in S3.** Annotorious liefert
das W3C-Format; Koordinaten sind Bildpixel der vollen Auflösung und damit unabhängig vom
Zoom. Pro Slide liegt eine Datei `annotations.json` neben den DICOM-Dateien: keine
Datenbank nötig, alles zu einem Slide an einem Ort. Gespeichert wird automatisch bei jeder
Änderung über die Events von Annotorious (create/update/delete → POST/PUT/DELETE).

**Vanilla TypeScript statt Framework.** Die Oberfläche besteht aus einer Liste und einem
Viewer; ein Framework hätte hier mehr Konzepte als Nutzen gebracht.

**Vite-Proxy für `/api`.** Frontend und Backend erscheinen dem Browser unter einer
Adresse, dadurch keine CORS-Probleme. In Produktion übernähme das ein Reverse Proxy (nginx).
Im Docker-Aufbau macht genau das nginx (`frontend/nginx.conf`).

**Upload mit Prüfung und Aufräumen.** Der Name wird auf sichere Zeichen beschränkt (kein
`../`), bestehende Slides werden nicht überschrieben. Übernommen werden nur Dateien mit
DICOM-Kennung (`DICM` an Byte 128), `DICOMDIR` wird übersprungen. Die Dateien werden in
1-MB-Stücken nach S3 gestreamt. Zum Schluss öffnet wsidicom den Slide testweise; schlägt das
fehl (z. B. nur ein Etikett-Bild), wird der Ordner wieder gelöscht. Im Frontend wird per
`XMLHttpRequest` hochgeladen, weil `fetch` keinen Upload-Fortschritt melden kann.

**Maßstabsbalken selbst gebaut.** Grundlage ist `mpp` (Mikrometer pro Pixel) aus `/info`.
Bei jeder Änderung des Ausschnitts gilt: µm pro Bildschirm-Pixel = `mpp` ÷ aktueller Zoom.
Daraus wird die größte runde Länge (1, 2, 5 × 10ⁿ µm) gewählt, die in 150 px passt, ab
1000 µm in mm angezeigt. Das bekannte Plugin `openseadragon-scalebar` wird nicht mehr
gepflegt; die eigene Lösung ist rund 50 Zeilen. Die Rechnung liegt getrennt in `scale.ts`
(ohne OpenSeadragon und DOM) und ist so mit Vitest ohne Browser testbar. Fehlt `mpp`, wird
kein Balken angezeigt statt eines falschen.

**Fläche wird berechnet, nicht gespeichert.** Die Formen liegen in Bild-Pixeln der vollen
Auflösung vor: Rechteck = Breite × Höhe, Polygon über die Gaußsche Trapezformel
(Shoelace-Formel) aus den Eckpunkten, dann × `mpp.x` × `mpp.y` für µm². Weil die Fläche
bei jeder Anzeige aus der Form berechnet wird, kann sie nach dem Verschieben oder Ändern
nie veralten, und das Backend bleibt unverändert.

**Docker.** Das Frontend-Image wird zweistufig gebaut: Node erzeugt die statischen Dateien,
ausgeliefert wird nur das Ergebnis mit nginx (kleines Image, kein Node im Betrieb). Im
Backend-Image werden die Abhängigkeiten vor dem Code installiert, damit Docker diese
Schicht bei Code-Änderungen wiederverwendet. Ein Healthcheck sorgt dafür, dass Backend und
Testdaten-Upload erst starten, wenn S3 wirklich antwortet. Im Docker-Netz erreichen sich
die Dienste über ihre Namen (`http://s3:9000`, `http://backend:8000`).

**Tests ohne Infrastruktur.** Die Kachel-Berechnung wird mit einem nachgebauten Slide
(Fake) getestet, der jeden Lesezugriff protokolliert; so lässt sich prüfen, aus welcher
DICOM-Stufe gelesen wird. API und Upload laufen gegen einen S3-Testserver (moto) im
Testprozess. Ergebnis: schnelle Tests ohne Docker, Netzwerk oder echte Daten.

## Bekannte Grenzen

- **Gleichzeitiges Annotieren:** Jede Änderung liest, ändert und schreibt die ganze
  `annotations.json`. Ein Lock schützt nur innerhalb eines Backend-Prozesses; bei mehreren
  Nutzern/Instanzen können Änderungen verloren gehen.
- **Kachel-Cache:** Kacheln werden bei jeder Anfrage neu berechnet (nur der Browser cacht).
- **Uploads laufen durchs Backend:** Bei Slides mit mehreren GB belastet das den Server.
- **Button-Icons** von OpenSeadragon werden von einem CDN geladen; ohne Internet fehlen sie
  (Bedienung per Maus funktioniert trotzdem).
- **`DICOMDIR`** wird vom Upload-Skript mit hochgeladen und vom Backend ignoriert
  (der Upload im Viewer überspringt die Datei).
- Keine Authentifizierung; Tests nur fürs Backend (Frontend nicht automatisiert getestet)

## Ausblick

- Annotationen in einer Datenbank (PostgreSQL/PostGIS, eine Zeile pro Annotation) oder als
  DICOM *Microscopy Bulk Simple Annotations* direkt beim Slide
- Originalkacheln durchreichen, wo möglich; Kachel-Cache (z. B. Redis oder CDN)
- Maßstabsbalken und Flächenmessung (µm² aus `mpp`)
- Etikett- und Übersichtsbild des Objektträgers anzeigen
- Browser-Tests fürs Frontend (Playwright)
- Große Uploads direkt vom Browser nach S3 (Presigned URLs), das Backend prüft nur noch
- Button-Icons lokal ausliefern statt vom CDN 
