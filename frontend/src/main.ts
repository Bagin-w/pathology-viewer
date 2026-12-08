import "./style.css";

import { getSlideInfo, listSlides, uploadSlide, type SlideInfo } from "./api";
import { AnnotationLayer, getLabel, type Tool } from "./annotations";
import { areaUm2, formatArea } from "./geometry";
import { ScaleBar } from "./scalebar";
import { createViewer, openSlide } from "./viewer";

const listElement = document.querySelector<HTMLUListElement>("#slide-list")!;
const infoElement = document.querySelector<HTMLParagraphElement>("#slide-info")!;
const annotationList = document.querySelector<HTMLUListElement>("#annotation-list")!;
const statusElement = document.querySelector<HTMLParagraphElement>("#status")!;
const uploadForm = document.querySelector<HTMLFormElement>("#upload-form")!;
const uploadFiles = document.querySelector<HTMLInputElement>("#upload-files")!;
const uploadName = document.querySelector<HTMLInputElement>("#upload-name")!;
const uploadProgress = document.querySelector<HTMLProgressElement>("#upload-progress")!;
const uploadStatus = document.querySelector<HTMLParagraphElement>("#upload-status")!;
const toolButtons = document.querySelectorAll<HTMLButtonElement>("#tools button");

const viewer = createViewer(document.querySelector<HTMLElement>("#viewer")!);
const annotations = new AnnotationLayer(viewer, renderAnnotations, showError);
const scaleBar = new ScaleBar(viewer);
let slideMpp: SlideInfo["mpp"] = null; // Pixelgröße des geöffneten Slides, für die Flächen

async function showSlide(slideId: string, item: HTMLLIElement): Promise<void> {
  // Markierung in der Liste umsetzen
  listElement.querySelectorAll("li").forEach((li) => li.classList.remove("active"));
  item.classList.add("active");
  statusElement.textContent = "";

  const info = await getSlideInfo(slideId);
  slideMpp = info.mpp;
  openSlide(viewer, slideId, info);
  scaleBar.setMpp(info.mpp?.x ?? null); // x und y sind bei allen Test-Slides gleich
  await annotations.open(slideId);
  selectTool("move");

  const mpp = info.mpp ? `, ${info.mpp.x.toFixed(3)} µm/px` : "";
  infoElement.textContent = `${info.width} × ${info.height} px${mpp}`;
}

// --- Werkzeuge: Bewegen / Rechteck / Polygon --------------------------------

function selectTool(tool: Tool): void {
  annotations.setTool(tool);
  toolButtons.forEach((b) => b.classList.toggle("active", b.dataset.tool === tool));
}

toolButtons.forEach((button) =>
  button.addEventListener("click", () => selectTool(button.dataset.tool as Tool)),
);

// --- Liste der Annotationen in der Seitenleiste -----------------------------

function renderAnnotations(): void {
  annotationList.replaceChildren(
    ...annotations.list().map((annotation, index) => {
      const item = document.createElement("li");
      item.classList.toggle("selected", annotations.isSelected(annotation.id));

      const label = document.createElement("input");
      label.placeholder = `Annotation ${index + 1}`;
      label.value = getLabel(annotation);
      // "change" feuert erst bei Enter oder Verlassen des Feldes, nicht bei jedem Tastendruck
      label.addEventListener("change", () => annotations.setLabel(annotation.id, label.value.trim()));

      const zoom = button("⌖", "Hinzoomen", () => annotations.zoomTo(annotation.id));
      const remove = button("✕", "Löschen", () => annotations.remove(annotation.id));

      item.append(label, zoom, remove);

      // Fläche unter der Zeile; wird bei jeder Änderung der Form neu berechnet
      const area = slideMpp && areaUm2(annotation, slideMpp);
      if (area !== null) {
        const areaElement = document.createElement("small");
        areaElement.className = "area";
        areaElement.textContent = `Fläche: ${formatArea(area)}`;
        item.append(areaElement);
      }
      return item;
    }),
  );
}

function button(text: string, title: string, onClick: () => void): HTMLButtonElement {
  const element = document.createElement("button");
  element.textContent = text;
  element.title = title;
  element.addEventListener("click", onClick);
  return element;
}

function showError(message: string): void {
  statusElement.textContent = message;
}

// --- Neuen Slide hochladen ---------------------------------------------------

// Name aus der ersten Datei vorschlagen: "Hamamatsu-2.zip" -> "Hamamatsu-2"
uploadFiles.addEventListener("change", () => {
  const first = uploadFiles.files?.[0];
  if (first && !uploadName.value) {
    uploadName.value = first.name.replace(/\.(zip|dcm)$/i, "").replace(/[^A-Za-z0-9._-]/g, "-");
  }
});

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault(); // Formular nicht klassisch abschicken, sondern per JavaScript
  const name = uploadName.value.trim();
  const button = uploadForm.querySelector("button")!;

  button.disabled = true;
  uploadProgress.hidden = false;
  uploadStatus.textContent = "Wird hochgeladen …";
  try {
    await uploadSlide(name, [...(uploadFiles.files ?? [])], (fraction) => {
      uploadProgress.value = fraction;
      // Alles übertragen: jetzt speichert das Backend nach S3 und prüft den Slide
      if (fraction >= 1) uploadStatus.textContent = "Wird gespeichert und geprüft …";
    });
    uploadStatus.textContent = `„${name}“ hinzugefügt`;
    uploadForm.reset();
    await loadSlides(name); // Liste neu laden und den neuen Slide öffnen
  } catch (error) {
    uploadStatus.textContent = `${error instanceof Error ? error.message : error}`;
  } finally {
    button.disabled = false;
    uploadProgress.hidden = true;
    uploadProgress.value = 0;
  }
});

// --- Start ------------------------------------------------------------------

// Lädt die Slide-Liste und öffnet den gewünschten (oder den ersten) Slide
async function loadSlides(selected?: string): Promise<void> {
  const slides = await listSlides();
  listElement.replaceChildren();
  for (const slideId of slides) {
    const item = document.createElement("li");
    item.textContent = slideId;
    item.addEventListener("click", () => showSlide(slideId, item));
    listElement.append(item);
  }
  const index = Math.max(0, selected ? slides.indexOf(selected) : 0);
  const item = listElement.querySelectorAll("li")[index];
  if (item) await showSlide(slides[index], item);
}

loadSlides().catch((error) => {
  infoElement.textContent = `Backend nicht erreichbar: ${error}`;
});
