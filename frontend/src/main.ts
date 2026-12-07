import "./style.css";

import { getSlideInfo, listSlides } from "./api";
import { AnnotationLayer, getLabel, type Tool } from "./annotations";
import { createViewer, openSlide } from "./viewer";

const listElement = document.querySelector<HTMLUListElement>("#slide-list")!;
const infoElement = document.querySelector<HTMLParagraphElement>("#slide-info")!;
const annotationList = document.querySelector<HTMLUListElement>("#annotation-list")!;
const statusElement = document.querySelector<HTMLParagraphElement>("#status")!;
const toolButtons = document.querySelectorAll<HTMLButtonElement>("#tools button");

const viewer = createViewer(document.querySelector<HTMLElement>("#viewer")!);
const annotations = new AnnotationLayer(viewer, renderAnnotations, showError);

async function showSlide(slideId: string, item: HTMLLIElement): Promise<void> {
  // Markierung in der Liste umsetzen
  listElement.querySelectorAll("li").forEach((li) => li.classList.remove("active"));
  item.classList.add("active");
  statusElement.textContent = "";

  const info = await getSlideInfo(slideId);
  openSlide(viewer, slideId, info);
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

// --- Start ------------------------------------------------------------------

async function init(): Promise<void> {
  try {
    const slides = await listSlides();
    for (const slideId of slides) {
      const item = document.createElement("li");
      item.textContent = slideId;
      item.addEventListener("click", () => showSlide(slideId, item));
      listElement.append(item);
    }
    // Den ersten Slide direkt anzeigen
    const first = listElement.querySelector("li");
    if (first) await showSlide(slides[0], first);
  } catch (error) {
    infoElement.textContent = `Backend nicht erreichbar: ${error}`;
  }
}

init();
