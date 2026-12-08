import { describe, expect, it } from "vitest";

import { formatLength, scaleBarSize } from "./scale";

describe("scaleBarSize", () => {
  it("wählt die größte runde Länge, die in den Balken passt", () => {
    // 2,5 µm/px * 150 px = 375 µm -> 200 µm, 80 px breit
    expect(scaleBarSize(2.5)).toEqual({ lengthUm: 200, widthPx: 80, label: "200 µm" });
  });

  it("nutzt die Stufen 1, 2 und 5", () => {
    expect(scaleBarSize(1).lengthUm).toBe(100); // max. 150 µm
    expect(scaleBarSize(2).lengthUm).toBe(200); // max. 300 µm
    expect(scaleBarSize(4).lengthUm).toBe(500); // max. 600 µm
  });

  it("nimmt die Länge genau, wenn sie exakt passt", () => {
    expect(scaleBarSize(1, 100).lengthUm).toBe(100);
  });

  it("funktioniert stark hineingezoomt (unter 1 µm)", () => {
    // 0,002 µm/px * 150 px = 0,3 µm -> 0,2 µm ohne Rundungsfehler
    expect(scaleBarSize(0.002)).toMatchObject({ lengthUm: 0.2, label: "0,2 µm" });
  });

  it("funktioniert stark herausgezoomt (Millimeter)", () => {
    // 100 µm/px * 150 px = 15 mm -> 10 mm
    expect(scaleBarSize(100)).toMatchObject({ lengthUm: 10000, label: "10 mm" });
  });

  it("Balken ist nie breiter als erlaubt und mindestens halb so breit", () => {
    for (const umPerPixel of [0.013, 0.26, 1.05, 7.7, 33, 420]) {
      const { widthPx } = scaleBarSize(umPerPixel);
      expect(widthPx).toBeLessThanOrEqual(150);
      expect(widthPx).toBeGreaterThan(150 / 2.5 - 1e-9);
    }
  });
});

describe("formatLength", () => {
  it("wechselt ab 1000 µm auf mm", () => {
    expect(formatLength(500)).toBe("500 µm");
    expect(formatLength(1000)).toBe("1 mm");
    expect(formatLength(2000)).toBe("2 mm");
  });
});
