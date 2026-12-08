import type { W3CImageAnnotation } from "@annotorious/openseadragon";
import { describe, expect, it } from "vitest";

import { areaUm2, formatArea, pixelArea, polygonArea } from "./geometry";

// Annotation so, wie Annotorious sie im W3C-Format speichert
function annotation(type: string, value: string): W3CImageAnnotation {
  return {
    "@context": "http://www.w3.org/ns/anno.jsonld",
    id: "a1",
    type: "Annotation",
    body: [],
    target: { source: "s1", selector: { type, value } },
  } as unknown as W3CImageAnnotation;
}

describe("polygonArea", () => {
  it("Quadrat", () => {
    expect(polygonArea([[0, 0], [10, 0], [10, 10], [0, 10]])).toBe(100);
  });

  it("Dreieck", () => {
    expect(polygonArea([[0, 0], [4, 0], [0, 3]])).toBe(6);
  });

  it("L-Form (nicht konvex)", () => {
    // 2x2-Quadrat mit fehlendem 1x1-Viertel
    expect(polygonArea([[0, 0], [2, 0], [2, 1], [1, 1], [1, 2], [0, 2]])).toBe(3);
  });

  it("Umlaufrichtung egal", () => {
    expect(polygonArea([[0, 10], [10, 10], [10, 0], [0, 0]])).toBe(100);
  });
});

describe("pixelArea", () => {
  it("Rechteck aus FragmentSelector", () => {
    expect(pixelArea(annotation("FragmentSelector", "xywh=pixel:100,200,30,40"))).toBe(1200);
  });

  it("Polygon aus SvgSelector", () => {
    const svg = '<svg><polygon points="0,0 4,0 0,3" /></svg>';
    expect(pixelArea(annotation("SvgSelector", svg))).toBe(6);
  });

  it("unbekannte Form -> null", () => {
    expect(pixelArea(annotation("SvgSelector", '<svg><ellipse cx="1" /></svg>'))).toBeNull();
  });
});

describe("areaUm2", () => {
  it("rechnet Pixel² mit der Pixelgröße um", () => {
    // 1000 x 1000 px bei 0,25 µm/px = 250 x 250 µm = 62.500 µm²
    const rect = annotation("FragmentSelector", "xywh=pixel:0,0,1000,1000");
    expect(areaUm2(rect, { x: 0.25, y: 0.25 })).toBe(62500);
  });
});

describe("formatArea", () => {
  it("kleine Flächen in µm²", () => {
    expect(formatArea(62500)).toBe("62.500 µm²");
    expect(formatArea(12.345)).toBe("12,3 µm²");
  });

  it("ab 1 mm² in mm²", () => {
    expect(formatArea(1_000_000)).toBe("1 mm²");
    expect(formatArea(4_237_000)).toBe("4,24 mm²");
  });
});
