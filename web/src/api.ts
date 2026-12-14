import type { GameView, NewGameRequest } from "./types";

// Empty in dev (Vite proxies /api) and in the container (same origin).
// Set VITE_API_BASE only when the API lives on another host.
const API_BASE = (import.meta.env.VITE_API_BASE ?? "").replace(/\/$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string" && body.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export function createGame(body: NewGameRequest): Promise<GameView> {
  return request("/api/games", { method: "POST", body: JSON.stringify(body) });
}

export function playMove(id: string, move: string): Promise<GameView> {
  return request(`/api/games/${id}/moves`, { method: "POST", body: JSON.stringify({ move }) });
}

export function playBot(id: string): Promise<GameView> {
  return request(`/api/games/${id}/bot`, { method: "POST" });
}

export function undoMove(id: string): Promise<GameView> {
  return request(`/api/games/${id}/undo`, { method: "POST" });
}

export function importUhp(id: string, game: string): Promise<GameView> {
  return request(`/api/games/${id}/uhp`, { method: "POST", body: JSON.stringify({ game }) });
}
