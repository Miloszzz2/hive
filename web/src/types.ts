export type ColorName = "white" | "black";
export type Mode = "human_bot" | "human_human" | "bot_bot";

export type Tile = {
  id: string;
  color: ColorName;
  kind: string;
  number: number;
};

export type Stack = {
  q: number;
  r: number;
  height: number;
  pieces: Tile[];
};

export type LegalMove = {
  uhp: string;
  piece: string | null;
  placement: boolean;
  pass: boolean;
  from: { q: number; r: number } | null;
  to: { q: number; r: number } | null;
};

export type GameView = {
  id: string;
  mode: Mode;
  human_color: ColorName;
  think_seconds: number;
  allow_queen_first: boolean;
  to_move: ColorName;
  turn: number;
  ply: number;
  result: string | null;
  bot_to_move: boolean;
  history: string[];
  game_string: string;
  last_dest: { q: number; r: number } | null;
  stacks: Stack[];
  reserve: Record<ColorName, Tile[]>;
  legal: LegalMove[];
};

export type NewGameRequest = {
  mode: Mode;
  human_color: ColorName;
  think_seconds: number;
  allow_queen_first: boolean;
};
