import { useEffect, useState } from "react";
import { createGame, importUhp, playBot, playMove, undoMove } from "./api";
import { Board } from "./Board";
import { BugIcon } from "./pieces";
import type { ColorName, GameView, LegalMove, NewGameRequest, Tile } from "./types";

const LABELS: Record<string, string> = {
  Q: "Queen",
  B: "Beetle",
  G: "Grasshopper",
  S: "Spider",
  A: "Ant",
};

export function App() {
  const [game, setGame] = useState<GameView | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dialog, setDialog] = useState(true);
  const [autoplay, setAutoplay] = useState(true);
  const [draft, setDraft] = useState<NewGameRequest>({
    mode: "human_bot",
    human_color: "white",
    think_seconds: 0.8,
    allow_queen_first: true,
  });
  const [uhpText, setUhpText] = useState("");

  useEffect(() => {
    if (!game || !game.bot_to_move || game.result) return;
    if (game.mode === "bot_bot" && !autoplay) return;
    let cancel = false;
    setThinking(true);
    setError(null);
    playBot(game.id)
      .then((next) => {
        if (!cancel) {
          setGame(next);
          setSelected(null);
          setUhpText(next.game_string);
        }
      })
      .catch((err: unknown) => {
        if (!cancel) setError(err instanceof Error ? err.message : "Bot failed");
      })
      .finally(() => {
        if (!cancel) setThinking(false);
      });
    return () => {
      cancel = true;
    };
  }, [game?.id, game?.ply, game?.bot_to_move, game?.result, game?.mode, autoplay]);

  async function start(body: NewGameRequest) {
    setError(null);
    setThinking(false);
    const next = await createGame(body);
    setGame(next);
    setSelected(null);
    setDialog(false);
    setUhpText(next.game_string);
  }

  async function choose(move: LegalMove) {
    if (!game || thinking) return;
    setError(null);
    try {
      const next = await playMove(game.id, move.uhp);
      setGame(next);
      setSelected(null);
      setUhpText(next.game_string);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Illegal move");
    }
  }

  async function askBot() {
    if (!game || thinking) return;
    setThinking(true);
    setError(null);
    try {
      const next = await playBot(game.id);
      setGame(next);
      setSelected(null);
      setUhpText(next.game_string);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Bot failed");
    } finally {
      setThinking(false);
    }
  }

  async function undo() {
    if (!game || thinking) return;
    setError(null);
    try {
      let next = await undoMove(game.id);
      if (game.mode === "human_bot" && next.bot_to_move && next.ply > 0) {
        next = await undoMove(game.id);
      }
      setGame(next);
      setSelected(null);
      setUhpText(next.game_string);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Nothing to undo");
    }
  }

  async function loadUhp() {
    if (!game) return;
    setError(null);
    try {
      const next = await importUhp(game.id, uhpText);
      setGame(next);
      setSelected(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not load that game");
    }
  }

  const pass = game?.legal.find((move) => move.pass);

  return (
    <div className="app">
      <header>
        <div className="brand">
          <span className="mark">Hive</span>
          <span className="sub">base game</span>
        </div>
        {game && (
          <div className="turn">
            <i className={game.to_move} />
            {game.result ? resultLabel(game.result) : `${cap(game.to_move)} to move · turn ${game.turn}`}
            {thinking && <em> thinking…</em>}
          </div>
        )}
        <div className="actions">
          <button type="button" onClick={() => setDialog(true)}>
            New game
          </button>
          <button type="button" onClick={() => void undo()} disabled={!game || game.ply === 0 || thinking}>
            Undo
          </button>
        </div>
      </header>
      {error && <p className="error">{error}</p>}
      <div className="stage">
        <main>
          {game ? (
            <Board
              game={game}
              selected={selected}
              disabled={thinking || Boolean(game.result) || game.bot_to_move}
              onSelect={setSelected}
              onDestination={(move) => void choose(move)}
            />
          ) : (
            <p className="empty">Start a game to lay the first tile.</p>
          )}
          <p className="hint">Scroll to zoom · drag the background to pan</p>
        </main>
        <aside>
          {game && (
            <>
              <Hand
                title="White"
                tiles={game.reserve.white}
                active={game.to_move === "white" && !game.bot_to_move && !game.result}
                selected={selected}
                onSelect={setSelected}
              />
              <Hand
                title="Black"
                tiles={game.reserve.black}
                active={game.to_move === "black" && !game.bot_to_move && !game.result}
                selected={selected}
                onSelect={setSelected}
              />
              {pass && !game.result && (
                <button type="button" className="pass" onClick={() => void choose(pass)} disabled={thinking}>
                  Pass
                </button>
              )}
              {game.mode === "bot_bot" && (
                <label className="auto">
                  <input
                    type="checkbox"
                    checked={autoplay}
                    onChange={(event) => setAutoplay(event.target.checked)}
                  />
                  Autoplay
                </label>
              )}
              {game.mode === "bot_bot" && !autoplay && game.bot_to_move && !game.result && (
                <button type="button" onClick={() => void askBot()} disabled={thinking}>
                  Play bot move
                </button>
              )}
              <h2>Moves</h2>
              <ol className="history">
                {game.history.map((text, index) => (
                  <li key={`${index}-${text}`}>{text}</li>
                ))}
              </ol>
              <h2>UHP</h2>
              <textarea value={uhpText} onChange={(event) => setUhpText(event.target.value)} rows={4} />
              <button type="button" onClick={() => void loadUhp()}>
                Load notation
              </button>
            </>
          )}
        </aside>
      </div>
      {dialog && (
        <dialog open className="sheet">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void start(draft);
            }}
          >
            <h2>New game</h2>
            <fieldset>
              <label>
                <input
                  type="radio"
                  name="mode"
                  checked={draft.mode === "human_bot"}
                  onChange={() => setDraft({ ...draft, mode: "human_bot" })}
                />
                You vs bot
              </label>
              <label>
                <input
                  type="radio"
                  name="mode"
                  checked={draft.mode === "human_human"}
                  onChange={() => setDraft({ ...draft, mode: "human_human" })}
                />
                Two players
              </label>
              <label>
                <input
                  type="radio"
                  name="mode"
                  checked={draft.mode === "bot_bot"}
                  onChange={() => setDraft({ ...draft, mode: "bot_bot" })}
                />
                Bot vs bot
              </label>
            </fieldset>
            {draft.mode === "human_bot" && (
              <label className="row">
                Your colour
                <select
                  value={draft.human_color}
                  onChange={(event) =>
                    setDraft({ ...draft, human_color: event.target.value as ColorName })
                  }
                >
                  <option value="white">White</option>
                  <option value="black">Black</option>
                </select>
              </label>
            )}
            <label className="row">
              Bot think time {draft.think_seconds.toFixed(1)}s
              <input
                type="range"
                min={0.2}
                max={1}
                step={0.1}
                value={draft.think_seconds}
                onChange={(event) => setDraft({ ...draft, think_seconds: Number(event.target.value) })}
              />
            </label>
            <label>
              <input
                type="checkbox"
                checked={draft.allow_queen_first}
                onChange={(event) => setDraft({ ...draft, allow_queen_first: event.target.checked })}
              />
              Queen may open (printed rules)
            </label>
            <div className="actions">
              <button type="submit">Start</button>
              {game && (
                <button type="button" onClick={() => setDialog(false)}>
                  Cancel
                </button>
              )}
            </div>
          </form>
        </dialog>
      )}
      {game?.result && <div className="banner">{resultLabel(game.result)}</div>}
    </div>
  );
}

function Hand({
  title,
  tiles,
  active,
  selected,
  onSelect,
}: {
  title: string;
  tiles: Tile[];
  active: boolean;
  selected: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <section className={active ? "hand live" : "hand"}>
      <h2>{title}</h2>
      <div className="tiles">
        {tiles.map((tile) => (
          <button
            key={tile.id}
            type="button"
            className={["tile", tile.color, selected === tile.id ? "on" : ""].filter(Boolean).join(" ")}
            disabled={!active}
            onClick={() => onSelect(tile.id)}
            title={LABELS[tile.kind] ?? tile.kind}
          >
            <BugIcon kind={tile.kind} color={tile.color} />
            <span>{tile.id}</span>
          </button>
        ))}
        {tiles.length === 0 && <p className="muted">Hand empty</p>}
      </div>
    </section>
  );
}

function cap(color: ColorName): string {
  return color === "white" ? "White" : "Black";
}

function resultLabel(result: string): string {
  if (result === "WhiteWins") return "White wins";
  if (result === "BlackWins") return "Black wins";
  if (result === "Draw") return "Draw";
  return result;
}
