import { useId } from "react";
import type { ColorName } from "./types";
import { roundedHexPath } from "./hex";

/**
 * Original flat icons for the base set (queen, beetle, grasshopper, spider,
 * soldier ant). Mosquito, ladybug, and pillbug are named on the engine enum
 * but cannot be placed, so they are not drawn.
 *
 * White tiles use deeper inks and dark outlines. Black tiles use the same
 * hues, brighter, so they read on a black tile. Artwork is geometric line-art:
 * thick strokes and flat fills, no gradients.
 */

export const SUPPORTED_KINDS = ["Q", "B", "G", "S", "A"] as const;

type Kind = (typeof SUPPORTED_KINDS)[number];

type Palette = {
  fill: string;
  line: string;
  mark: string;
  accent: string;
};

type TilePaint = {
  fill: string;
  edge: string;
  under: string;
};

const PALETTES: Record<Kind, Record<ColorName, Palette>> = {
  Q: {
    white: { fill: "#e2a514", line: "#5a3a0c", mark: "#7a4e08", accent: "#f0c84a" },
    black: { fill: "#ffe14a", line: "#fff6cc", mark: "#9a5600", accent: "#fff4b0" },
  },
  B: {
    white: { fill: "#e56d7e", line: "#a34e22", mark: "#a34e22", accent: "#c4622a" },
    black: { fill: "#a86830", line: "#ff7eb3", mark: "#ff7eb3", accent: "#ff7eb3" },
  },
  G: {
    white: { fill: "#1c8a34", line: "#0d3b16", mark: "#0d3b16", accent: "#1c8a34" },
    black: { fill: "#3dff6a", line: "#e4ffe8", mark: "#e4ffe8", accent: "#3dff6a" },
  },
  S: {
    white: { fill: "#7a32b8", line: "#3b1468", mark: "#3b1468", accent: "#7a32b8" },
    black: { fill: "#d070ff", line: "#f6e4ff", mark: "#f6e4ff", accent: "#d070ff" },
  },
  A: {
    white: { fill: "#0e7c96", line: "#073444", mark: "#073444", accent: "#0e7c96" },
    black: { fill: "#2ee6ff", line: "#d6fbff", mark: "#d6fbff", accent: "#2ee6ff" },
  },
};

const TILES: Record<ColorName, TilePaint> = {
  white: { fill: "#f7f3ea", edge: "#cfc6b4", under: "#e4d9c4" },
  black: { fill: "#101010", edge: "#5c5c5c", under: "#3a3a3a" },
};

/** How much of the tile's flat-to-flat width the 100×100 insect drawing uses. */
const ICON_FIT = 0.9;

export function paletteFor(kind: string, color: ColorName): Palette {
  if (isKind(kind)) return PALETTES[kind][color];
  if (color === "white") {
    return { fill: "#8d8478", line: "#3a342c", mark: "#3a342c", accent: "#8d8478" };
  }
  return { fill: "#e6dfd2", line: "#ffffff", mark: "#ffffff", accent: "#e6dfd2" };
}

export function tilePaint(color: ColorName): TilePaint {
  return TILES[color];
}

export function insectTransform(tileWidth: number): string {
  const scale = (tileWidth * ICON_FIT) / 100;
  const shift = -50 * scale;
  return `translate(${shift} ${shift}) scale(${scale})`;
}

function isKind(kind: string): kind is Kind {
  return (SUPPORTED_KINDS as readonly string[]).includes(kind);
}

export function BugIcon({
  kind,
  color,
  inline = false,
}: {
  kind: string;
  color: ColorName;
  inline?: boolean;
}) {
  const art = <Insect kind={kind} color={color} />;
  if (inline) return <g>{art}</g>;
  const tile = tilePaint(color);
  return (
    <svg viewBox="0 0 100 100" className="bug" aria-hidden="true">
      <path
        d={roundedHexPath(50, 50, 45, 10)}
        fill={tile.fill}
        stroke={tile.edge}
        strokeWidth={2.4}
      />
      <g transform="translate(50 50) scale(0.73) translate(-50 -50)">{art}</g>
    </svg>
  );
}

function Insect({ kind, color }: { kind: string; color: ColorName }) {
  const palette = paletteFor(kind, color);
  if (kind === "Q") return <Queen palette={palette} />;
  if (kind === "B") return <Beetle palette={palette} />;
  if (kind === "G") return <Grasshopper palette={palette} />;
  if (kind === "S") return <Spider palette={palette} />;
  if (kind === "A") return <Ant palette={palette} />;
  return <circle cx={50} cy={50} r={16} fill={palette.fill} stroke={palette.line} strokeWidth={4} />;
}

function Queen({ palette }: { palette: Palette }) {
  const clip = `q${useId().replace(/:/g, "")}`;
  return (
    <g strokeLinejoin="round" strokeLinecap="round">
      <path d={WING} fill={palette.accent} stroke={palette.line} strokeWidth={4.5} />
      <path
        d={WING}
        fill={palette.accent}
        stroke={palette.line}
        strokeWidth={4.5}
        transform="translate(100 0) scale(-1 1)"
      />
      <ellipse cx={50} cy={66} rx={14} ry={17} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
      <clipPath id={clip}>
        <ellipse cx={50} cy={66} rx={11.5} ry={14.5} />
      </clipPath>
      <g clipPath={`url(#${clip})`}>
        <path d="M 36 54 L 50 63 L 64 54 L 64 59 L 50 68 L 36 59 Z" fill={palette.mark} />
        <path d="M 36 66 L 50 75 L 64 66 L 64 71 L 50 80 L 36 71 Z" fill={palette.mark} />
        <path d="M 38 77 L 50 84 L 62 77 L 62 81 L 50 88 L 38 81 Z" fill={palette.mark} />
      </g>
      <ellipse cx={50} cy={46} rx={10} ry={8} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
      <circle cx={50} cy={31} r={8} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
      <path d="M 44 25 Q 32 12 26 18" fill="none" stroke={palette.line} strokeWidth={3.6} />
      <path d="M 56 25 Q 68 12 74 18" fill="none" stroke={palette.line} strokeWidth={3.6} />
    </g>
  );
}

/** Wide horizontal wing. The right wing is this path mirrored. */
const WING = "M 47 40 C 30 26, 8 32, 7 48 C 8 64, 30 60, 47 52 Z";

function Beetle({ palette }: { palette: Palette }) {
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d="M 40 40 C 28 30, 14 24, 20 14" stroke={palette.accent} strokeWidth={8} />
      <path d="M 26 26 L 16 32" stroke={palette.accent} strokeWidth={6.5} />
      <path d="M 60 40 C 72 30, 86 24, 80 14" stroke={palette.accent} strokeWidth={8} />
      <path d="M 74 26 L 84 32" stroke={palette.accent} strokeWidth={6.5} />
      <ellipse cx={50} cy={64} rx={18} ry={23} fill={palette.fill} stroke={palette.line} strokeWidth={5} />
      <path d="M 50 48 L 50 82" stroke={palette.mark} strokeWidth={3.8} />
      <ellipse cx={50} cy={38} rx={11} ry={8} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
    </g>
  );
}

function Grasshopper({ palette }: { palette: Palette }) {
  return (
    <g strokeLinejoin="round" strokeLinecap="round">
      <Limbs paths={[HOPPER_LEGS]} line={palette.line} fill={palette.fill} width={11} />
      <ellipse cx={50} cy={60} rx={7} ry={24} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
      <circle cx={50} cy={30} r={7.5} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
      <path d="M 45 24 L 36 11" fill="none" stroke={palette.line} strokeWidth={3.5} />
      <path d="M 55 24 L 64 11" fill="none" stroke={palette.line} strokeWidth={3.5} />
    </g>
  );
}

/** Folded hind legs. The five corners read as an M over the long body. */
const HOPPER_LEGS = "M 12 36 L 30 72 L 50 34 L 70 72 L 88 36";

function Spider({ palette }: { palette: Palette }) {
  return (
    <g strokeLinejoin="round">
      <Limbs paths={SPIDER_LEGS} line={palette.line} fill={palette.fill} width={7.5} />
      <path
        d={roundedHexPath(50, 66, 18, 2.4)}
        fill={palette.fill}
        stroke={palette.line}
        strokeWidth={4.5}
        transform="rotate(30 50 66)"
      />
      <circle cx={50} cy={36} r={9} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
    </g>
  );
}

const SPIDER_LEGS = [
  "M 44 32 Q 26 14 18 28",
  "M 40 42 Q 10 32 14 50",
  "M 40 54 Q 12 68 20 82",
  "M 48 64 Q 32 84 42 90",
  "M 56 32 Q 74 14 82 28",
  "M 60 42 Q 90 32 86 50",
  "M 60 54 Q 88 68 80 82",
  "M 52 64 Q 68 84 58 90",
] as const;

function Ant({ palette }: { palette: Palette }) {
  return (
    <g strokeLinejoin="round" strokeLinecap="round">
      <Limbs paths={ANT_LEGS} line={palette.line} fill={palette.fill} width={6.5} />
      <path d="M 44 24 L 30 10 L 22 16" fill="none" stroke={palette.line} strokeWidth={3.6} />
      <path d="M 56 24 L 70 10 L 78 16" fill="none" stroke={palette.line} strokeWidth={3.6} />
      <circle cx={50} cy={28} r={8.5} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
      <ellipse cx={50} cy={50} rx={8} ry={8.5} fill={palette.fill} stroke={palette.line} strokeWidth={4.5} />
      <path
        d={roundedHexPath(50, 76, 13.5, 3)}
        fill={palette.fill}
        stroke={palette.line}
        strokeWidth={4.5}
        transform="rotate(30 50 76)"
      />
    </g>
  );
}

const ANT_LEGS = [
  "M 42 44 L 16 32",
  "M 40 50 L 12 52",
  "M 42 56 L 18 72",
  "M 58 44 L 84 32",
  "M 60 50 L 88 52",
  "M 58 56 L 82 72",
] as const;

function Limbs({
  paths,
  line,
  fill,
  width,
}: {
  paths: readonly string[];
  line: string;
  fill: string;
  width: number;
}) {
  const inner = Math.max(2.4, width - 3.6);
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      {paths.map((d) => (
        <path key={`edge-${d}`} d={d} stroke={line} strokeWidth={width} />
      ))}
      {paths.map((d) => (
        <path key={`ink-${d}`} d={d} stroke={fill} strokeWidth={inner} />
      ))}
    </g>
  );
}
