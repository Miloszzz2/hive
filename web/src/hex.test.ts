import { axialRound, axialToPixel, hexPoints, pixelToAxial, roundedHexPath } from "./hex";

describe("axial pixels", () => {
  it("puts the origin at zero and east to the right", () => {
    expect(axialToPixel(0, 0, 10)).toEqual({ x: 0, y: 0 });
    const east = axialToPixel(1, 0, 10);
    expect(east.x).toBeGreaterThan(0);
    expect(Math.abs(east.y)).toBeLessThan(1e-9);
  });

  it("round-trips lattice points", () => {
    const samples = [
      [0, 0],
      [1, 0],
      [1, -1],
      [0, -1],
      [-1, 0],
      [-1, 1],
      [0, 1],
      [3, -2],
    ];
    for (const [q, r] of samples) {
      const pixel = axialToPixel(q, r, 28);
      expect(pixelToAxial(pixel.x, pixel.y, 28)).toEqual({ q, r });
    }
  });

  it("snaps a point just off a hex back onto it", () => {
    const pixel = axialToPixel(2, -1, 20);
    expect(pixelToAxial(pixel.x + 2, pixel.y - 1, 20)).toEqual({ q: 2, r: -1 });
    expect(axialRound(0.1, -0.2)).toEqual({ q: 0, r: 0 });
  });

  it("draws six corners", () => {
    const points = hexPoints(0, 0, 10).split(" ");
    expect(points).toHaveLength(6);
  });

  it("rounds each corner and closes the hex", () => {
    const path = roundedHexPath(0, 0, 10, 2);
    expect(path.startsWith("M ")).toBe(true);
    expect(path.endsWith("Z")).toBe(true);
    expect(path.match(/ Q /g)).toHaveLength(6);
    const sharp = hexPoints(0, 0, 10);
    expect(path).not.toBe(sharp);
  });
});
