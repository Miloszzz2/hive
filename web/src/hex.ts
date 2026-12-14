/** Pointy-top axial hex math. Matches the engine: +q east, +r southeast. */

export const SQRT3 = Math.sqrt(3);

export function axialToPixel(q: number, r: number, size: number): { x: number; y: number } {
  return {
    x: size * (SQRT3 * q + (SQRT3 / 2) * r),
    y: size * (3 / 2) * r,
  };
}

export function axialRound(q: number, r: number): { q: number; r: number } {
  const s = -q - r;
  let rq = Math.round(q);
  let rr = Math.round(r);
  const rs = Math.round(s);
  const dq = Math.abs(rq - q);
  const dr = Math.abs(rr - r);
  const ds = Math.abs(rs - s);
  if (dq > dr && dq > ds) {
    rq = -rr - rs;
  } else if (dr > ds) {
    rr = -rq - rs;
  }
  return { q: snapZero(rq), r: snapZero(rr) };
}

function snapZero(value: number): number {
  return value === 0 ? 0 : value;
}

export function pixelToAxial(x: number, y: number, size: number): { q: number; r: number } {
  const q = ((SQRT3 / 3) * x - (1 / 3) * y) / size;
  const r = ((2 / 3) * y) / size;
  return axialRound(q, r);
}

/** Polygon points for a pointy-top hex centered at (cx, cy). */
export function hexPoints(cx: number, cy: number, size: number): string {
  const parts: string[] = [];
  for (let i = 0; i < 6; i += 1) {
    const angle = (Math.PI / 180) * (60 * i - 30);
    parts.push(`${cx + size * Math.cos(angle)},${cy + size * Math.sin(angle)}`);
  }
  return parts.join(" ");
}

/**
 * Pointy-top hex with rounded vertices. `radius` is the distance along each
 * edge from the sharp corner to where the curve begins. The flat sides stay
 * on the same hex as {@link hexPoints}, so the tile still meets its neighbours.
 */
export function roundedHexPath(cx: number, cy: number, size: number, radius: number): string {
  const corners: { x: number; y: number }[] = [];
  for (let i = 0; i < 6; i += 1) {
    const angle = (Math.PI / 180) * (60 * i - 30);
    corners.push({ x: cx + size * Math.cos(angle), y: cy + size * Math.sin(angle) });
  }
  const inset = Math.max(0, Math.min(radius, size * 0.45));
  let path = "";
  for (let i = 0; i < 6; i += 1) {
    const prev = corners[(i + 5) % 6];
    const curr = corners[i];
    const next = corners[(i + 1) % 6];
    const toward = unit(curr.x - prev.x, curr.y - prev.y);
    const away = unit(next.x - curr.x, next.y - curr.y);
    const start = { x: curr.x - toward.x * inset, y: curr.y - toward.y * inset };
    const end = { x: curr.x + away.x * inset, y: curr.y + away.y * inset };
    path += i === 0 ? `M ${n(start.x)} ${n(start.y)}` : ` L ${n(start.x)} ${n(start.y)}`;
    path += ` Q ${n(curr.x)} ${n(curr.y)} ${n(end.x)} ${n(end.y)}`;
  }
  return `${path} Z`;
}

function unit(x: number, y: number): { x: number; y: number } {
  const length = Math.hypot(x, y) || 1;
  return { x: x / length, y: y / length };
}

function n(value: number): string {
  const rounded = Math.round(value * 100) / 100;
  return Object.is(rounded, -0) ? "0" : String(rounded);
}
