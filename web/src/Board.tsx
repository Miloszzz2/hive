import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { axialToPixel, hexPoints, roundedHexPath, SQRT3 } from "./hex";
import { BugIcon, insectTransform, tilePaint } from "./pieces";
import type { GameView, LegalMove, Stack } from "./types";

const SIZE = 38;

type Props = {
  game: GameView;
  selected: string | null;
  disabled: boolean;
  onSelect: (pieceId: string) => void;
  onDestination: (move: LegalMove) => void;
};

export function Board({ game, selected, disabled, onSelect, onDestination }: Props) {
  const [cam, setCam] = useState({ x: 0, y: 0, k: 1 });
  const drag = useRef<{ x: number; y: number; cx: number; cy: number } | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [box, setBox] = useState({ w: 900, h: 700 });

  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    const update = () => setBox({ w: el.clientWidth, h: el.clientHeight });
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    const wheel = (event: WheelEvent) => {
      event.preventDefault();
      setCam((current) => ({
        ...current,
        k: Math.min(2.6, Math.max(0.45, current.k * (event.deltaY > 0 ? 0.92 : 1.08))),
      }));
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => {
      observer.disconnect();
      el.removeEventListener("wheel", wheel);
    };
  }, []);

  const dests = selected
    ? game.legal.filter((move) => move.piece === selected && move.to)
    : [];
  const cells = new Map<string, Stack>();
  for (const stack of game.stacks) cells.set(`${stack.q},${stack.r}`, stack);

  function onPointerDown(event: ReactPointerEvent) {
    if ((event.target as Element).closest(".hex")) return;
    drag.current = { x: event.clientX, y: event.clientY, cx: cam.x, cy: cam.y };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function onPointerMove(event: ReactPointerEvent) {
    if (!drag.current) return;
    setCam({
      ...cam,
      x: drag.current.cx + event.clientX - drag.current.x,
      y: drag.current.cy + event.clientY - drag.current.y,
    });
  }

  function onPointerUp() {
    drag.current = null;
  }

  const marks: { q: number; r: number; kind: "piece" | "dest" }[] = game.stacks.map((stack) => ({
    q: stack.q,
    r: stack.r,
    kind: "piece",
  }));
  for (const move of dests) {
    if (!move.to) continue;
    const key = `${move.to.q},${move.to.r}`;
    if (!cells.has(key)) marks.push({ q: move.to.q, r: move.to.r, kind: "dest" });
  }

  return (
    <svg
      ref={svgRef}
      className="board"
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
    >
      <defs>
        <filter
          id="boardTileShadow"
          x="-35%"
          y="-35%"
          width="170%"
          height="185%"
          colorInterpolationFilters="sRGB"
        >
          <feDropShadow dx="0" dy="2" stdDeviation="1.7" floodColor="#000000" floodOpacity="0.42" />
        </filter>
      </defs>
      <g transform={`translate(${box.w / 2 + cam.x} ${box.h / 2 + cam.y}) scale(${cam.k})`}>
        <g transform="translate(0 0)">
          {marks.map((mark) => {
            const pixel = axialToPixel(mark.q, mark.r, SIZE);
            return (
              <HexCell
                key={`${mark.q},${mark.r}`}
                q={mark.q}
                r={mark.r}
                x={pixel.x}
                y={pixel.y}
                game={game}
                selected={selected}
                dests={dests}
                disabled={disabled}
                onSelect={onSelect}
                onDestination={onDestination}
              />
            );
          })}
        </g>
      </g>
    </svg>
  );
}

function HexCell({
  q,
  r,
  x,
  y,
  game,
  selected,
  dests,
  disabled,
  onSelect,
  onDestination,
}: {
  q: number;
  r: number;
  x: number;
  y: number;
  game: GameView;
  selected: string | null;
  dests: LegalMove[];
  disabled: boolean;
  onSelect: (pieceId: string) => void;
  onDestination: (move: LegalMove) => void;
}) {
  const stack = game.stacks.find((item) => item.q === q && item.r === r);
  const top = stack?.pieces[stack.pieces.length - 1];
  const buried = stack && stack.pieces.length > 1 ? stack.pieces[stack.pieces.length - 2] : undefined;
  const landing = dests.find((move) => move.to && move.to.q === q && move.to.r === r);
  const last = game.last_dest && game.last_dest.q === q && game.last_dest.r === r;
  const selectedHere = top && top.id === selected;
  const canGrab =
    !disabled && top && top.color === game.to_move && !game.result && !game.bot_to_move;

  function click() {
    if (disabled) return;
    if (landing) {
      onDestination(landing);
      return;
    }
    if (canGrab && top) onSelect(top.id);
  }

  const className = [
    "hex",
    top ? top.color : "",
    landing ? "dest" : "",
    last ? "last" : "",
    selectedHere ? "selected" : "",
    canGrab ? "live" : "",
  ]
    .filter(Boolean)
    .join(" ");

  const radius = SIZE - 1;
  const tile = top ? tilePaint(top.color) : null;
  const under = buried ? tilePaint(buried.color) : null;
  const badgeY = radius * 0.72;

  return (
    <g className={className} transform={`translate(${x} ${y})`} onClick={click}>
      {under && (
        <path
          className="under"
          d={roundedHexPath(3, 4, SIZE - 6, 6)}
          fill={under.fill}
          stroke={under.edge}
        />
      )}
      {tile ? (
        <path
          className="tile"
          d={roundedHexPath(0, 0, radius, 8)}
          fill={tile.fill}
          stroke={tile.edge}
          filter="url(#boardTileShadow)"
        />
      ) : (
        <path className="empty" d={roundedHexPath(0, 0, radius, 8)} />
      )}
      {top && (
        <g transform={insectTransform(radius * SQRT3)}>
          <BugIcon kind={top.kind} color={top.color} inline />
        </g>
      )}
      {stack && stack.height > 1 && (
        <g className="height">
          <circle cy={badgeY} r={7} />
          <text y={badgeY}>{stack.height}</text>
        </g>
      )}
      <polygon className="hit" points={hexPoints(0, 0, radius)} />
    </g>
  );
}
