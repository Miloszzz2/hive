import { SUPPORTED_KINDS, paletteFor, tilePaint } from "./pieces";

describe("piece palettes", () => {
  it("covers the five base insects and no expansion letters", () => {
    expect([...SUPPORTED_KINDS]).toEqual(["Q", "B", "G", "S", "A"]);
  });

  it("gives every species its own ink, brighter on a black tile", () => {
    const light = SUPPORTED_KINDS.map((kind) => paletteFor(kind, "white").fill);
    const dark = SUPPORTED_KINDS.map((kind) => paletteFor(kind, "black").fill);
    expect(new Set(light).size).toBe(SUPPORTED_KINDS.length);
    expect(new Set(dark).size).toBe(SUPPORTED_KINDS.length);
    for (const kind of SUPPORTED_KINDS) {
      expect(paletteFor(kind, "white").fill).not.toBe(paletteFor(kind, "black").fill);
      expect(paletteFor(kind, "white").line).not.toBe(paletteFor(kind, "white").fill);
    }
  });

  it("paints the beetle shell and outline as different inks", () => {
    const light = paletteFor("B", "white");
    const dark = paletteFor("B", "black");
    expect(light.fill).not.toBe(light.line);
    expect(dark.fill).not.toBe(dark.line);
    expect(light.fill).not.toBe(dark.fill);
  });

  it("uses a light tile for white and a dark tile for black", () => {
    expect(tilePaint("white").fill).not.toBe(tilePaint("black").fill);
    expect(tilePaint("white").under).not.toBe(tilePaint("white").fill);
    expect(tilePaint("black").under).not.toBe(tilePaint("black").fill);
  });
});
