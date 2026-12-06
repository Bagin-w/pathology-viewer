import "./style.css";

import { getSlideInfo, listSlides } from "./api";
import { createViewer, openSlide } from "./viewer";

const listElement = document.querySelector<HTMLUListElement>("#slide-list")!;
const infoElement = document.querySelector<HTMLParagraphElement>("#slide-info")!;
const viewer = createViewer(document.querySelector<HTMLElement>("#viewer")!);

async function showSlide(slideId: string, item: HTMLLIElement): Promise<void> {
  // Markierung in der Liste umsetzen
  listElement.querySelectorAll("li").forEach((li) => li.classList.remove("active"));
  item.classList.add("active");

  const info = await getSlideInfo(slideId);
  openSlide(viewer, slideId, info);

  const mpp = info.mpp ? `, ${info.mpp.x.toFixed(3)} µm/px` : "";
  infoElement.textContent = `${info.width} × ${info.height} px${mpp}`;
}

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
