# Pathology Viewer

Webbasierter Viewer für DICOM-Whole-Slide-Images (WSI). Die Slides liegen in einem
S3-kompatiblen Objektspeicher; der Viewer unterstützt Zoom, Pan, Übersichtskarte und
Annotationen (Rechteck, Polygon, mit Beschriftung).

Testdaten: [OpenSlide DICOM-Testdaten](https://openslide.cs.cmu.edu/download/openslide-testdata/DICOM/)
(`Leica-4`, JPEG, sparse gekachelt; `JP2K-33003-1-v2`, JPEG 2000).

## Architektur

Die Anwendung besteht aus drei Teilen, die nacheinander angesprochen werden:

1. **Frontend** (TypeScript, Vite, OpenSeadragon, Annotorious, Port 5173)
  - zeigt die Slide-Liste und den Viewer mit Zoom, Pan und Übersichtskarte
  - zeichnet Annotationen und schickt Änderungen ans Backend
  - alle Anfragen gehen an `/api/...`, der Vite-Dev-Server leitet sie an das Backend weiter
2. **Backend** (Python, FastAPI, wsidicom, s3fs, Pillow, Port 8000)
  - listet die Slides und liefert deren Metadaten
  - rechnet die DICOM-Bildpyramide in Deep-Zoom-Kacheln (JPEG, 256 × 256 px) um
  - liest dafür per HTTP Range Requests nur die benötigten Bytes aus S3
  - speichert und lädt Annotationen
3. **S3-Speicher** (RustFS in Docker, API auf Port 9000, Web-Konsole auf Port 9001)
  - Bucket `slides`, darin ein Ordner pro Slide:
    - `<slide>/*.dcm`: die DICOM-Dateien, eine pro Bildstufe
    - `<slide>/annotations.json`: die Annotationen dieses Slides

### API

| Methode | Pfad | Beschreibung |
|---|---|---|
| GET | `/slides` | Liste der Slides (= Ordner im Bucket) |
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


Start ohne automatisches Docker Skript:
```bash 
# 1. Zugangsdaten anlegen (Werte nach Belieben ändern)
cp .env.example .env

# 2. S3-Speicher starten  (Web-Konsole: http://localhost:9001)
docker compose up -d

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
```

Bedienung: 
- Mausrad = Zoom, 
- Ziehen = Verschieben. 
- **Rechteck**: mit gedrückter Maus aufziehen. 
- **Polygon**: Punkte anklicken, zum Schließen erneut auf den ersten Punkt.
- **Bewegen**: Annotation anklicken, um sie zu verschieben oder zu ändern.
- [Beschriftung in der Seitenleiste eintippen und mit Enter bestätigen.]

## Projektstruktur

```
docker-compose.yml        S3-Speicher (RustFS)
.env.example              Vorlage für Zugangsdaten (.env wird nicht committet)
scripts/
  upload_testdata.py      Testdaten herunterladen und nach S3 hochladen
backend/app/
  config.py               Einstellungen aus .env
  slides.py               S3-Zugriff, wsidicom, Umrechnung auf Deep-Zoom-Kacheln
  annotations.py          Annotationen als JSON in S3
  main.py                 HTTP-Endpunkte
frontend/src/
  api.ts                  Alle Aufrufe ans Backend, Typen
  viewer.ts               OpenSeadragon-Einrichtung, eigene Kachelquelle
  annotations.ts          Annotorious mit Backend verbinden
  main.ts                 Seitenleiste, Werkzeuge, Ablauf
```

## Entscheidungen

**S3 lesen mit Range Requests.** wsidicom öffnet die DICOM-Dateien über s3fs direkt in S3
und liest nur die Bytes, die für eine Kachel nötig sind (Offset-Tabellen + einzelne Frames).
Ein Slide kann mehrere GB groß sein, eine Kachel braucht nur wenige KB. Geöffnete Slides
werden im Backend gecacht (`lru_cache`, max. 8), damit die Metadaten nicht bei jeder Kachel
neu gelesen werden.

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

## Bekannte Grenzen

- **Gleichzeitiges Annotieren:** Jede Änderung liest, ändert und schreibt die ganze
  `annotations.json`. Ein Lock schützt nur innerhalb eines Backend-Prozesses; bei mehreren
  Nutzern/Instanzen können Änderungen verloren gehen.
- **Kachel-Cache:** Kacheln werden bei jeder Anfrage neu berechnet (nur der Browser cacht).
- **Button-Icons** von OpenSeadragon werden von einem CDN geladen; ohne Internet fehlen sie
  (Bedienung per Maus funktioniert trotzdem).
- **`DICOMDIR`** wird vom Upload-Skript mit hochgeladen und vom Backend ignoriert.
- Keine Authentifizierung; Tests nur fürs Backend (Frontend nicht automatisiert getestet)

## Ausblick

- Annotationen in einer Datenbank (PostgreSQL/PostGIS, eine Zeile pro Annotation) oder als
  DICOM *Microscopy Bulk Simple Annotations* direkt beim Slide
- Originalkacheln durchreichen, wo möglich; Kachel-Cache (z. B. Redis oder CDN)
- Maßstabsbalken und Flächenmessung (µm² aus `mpp`)
- Etikett- und Übersichtsbild des Objektträgers anzeigen
- Browser-Tests fürs Frontend (Playwright) 
