import type { ColorName } from "./types";

const ink = (color: ColorName) => (color === "white" ? "#2a2118" : "#f3e6c8");
const fill = (color: ColorName) => (color === "white" ? "#f7f1e4" : "#2b241c");

export function BugIcon({
  kind,
  color,
  inline = false,
}: {
  kind: string;
  color: ColorName;
  inline?: boolean;
}) {
  const stroke = ink(color);
  const body = fill(color);
  const art = (
    <>
      {kind === "Q" && <Queen stroke={stroke} body={body} />}
      {kind === "B" && <Beetle stroke={stroke} body={body} />}
      {kind === "G" && <Grasshopper stroke={stroke} body={body} />}
      {kind === "S" && <Spider stroke={stroke} body={body} />}
      {kind === "A" && <Ant stroke={stroke} body={body} />}
    </>
  );
  if (inline) {
    return <g transform="translate(-22 -24) scale(0.7)">{art}</g>;
  }
  return (
    <svg viewBox="0 0 64 64" className="bug" aria-hidden="true">
      {art}
    </svg>
  );
}

function Queen({ stroke, body }: { stroke: string; body: string }) {
  return (
    <g fill={body} stroke={stroke} strokeWidth="2.4" strokeLinejoin="round">
      <polygon points="32,8 36,16 44,16 38,21 40,29 32,25 24,29 26,21 20,16 28,16" />
      <ellipse cx="32" cy="42" rx="14" ry="12" />
      <circle cx="27" cy="40" r="1.4" fill={stroke} stroke="none" />
      <circle cx="37" cy="40" r="1.4" fill={stroke} stroke="none" />
    </g>
  );
}

function Beetle({ stroke, body }: { stroke: string; body: string }) {
  return (
    <g fill={body} stroke={stroke} strokeWidth="2.2" strokeLinecap="round">
      <path d="M14 36 L6 28 M50 36 L58 28 M16 44 L8 50 M48 44 L56 50 M18 28 L10 18 M46 28 L54 18" />
      <ellipse cx="32" cy="38" rx="16" ry="14" />
      <circle cx="32" cy="24" r="7" />
    </g>
  );
}

function Grasshopper({ stroke, body }: { stroke: string; body: string }) {
  return (
    <g fill={body} stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 40 Q10 18 22 14 M44 40 Q54 18 42 14 M24 46 L16 58 M40 46 L48 58" fill="none" />
      <ellipse cx="32" cy="36" rx="10" ry="16" />
      <circle cx="32" cy="18" r="6" />
    </g>
  );
}

function Spider({ stroke, body }: { stroke: string; body: string }) {
  return (
    <g fill="none" stroke={stroke} strokeWidth="2.2" strokeLinecap="round">
      <path d="M24 30 L10 18 M24 34 L8 34 M24 38 L10 48 M40 30 L54 18 M40 34 L56 34 M40 38 L54 48 M28 26 L22 12 M36 26 L42 12" />
      <ellipse cx="32" cy="36" rx="12" ry="10" fill={body} />
      <circle cx="32" cy="24" r="6" fill={body} />
    </g>
  );
}

function Ant({ stroke, body }: { stroke: string; body: string }) {
  return (
    <g fill={body} stroke={stroke} strokeWidth="2.2" strokeLinecap="round">
      <path d="M28 16 L22 8 M36 16 L42 8" fill="none" />
      <circle cx="32" cy="18" r="6" />
      <ellipse cx="32" cy="32" rx="7" ry="8" />
      <ellipse cx="32" cy="48" rx="9" ry="8" />
    </g>
  );
}
