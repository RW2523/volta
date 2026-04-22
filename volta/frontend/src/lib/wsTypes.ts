/**
 * Mirrors `app/ws/schemas.py` server JSON events (subset used by UI).
 * Keep aligned with `architecture.md` §10.2.
 */

export type ConnectionStatus = "disconnected" | "connecting" | "connected" | "error";

export type UiConversationPhase =
  | "idle"
  | "listening"
  | "room_passive"
  | "processing"
  | "generating"
  | "speaking";

export type ServerJsonEvent = {
  type: string;
  [key: string]: unknown;
};

export const SAMPLE_RATE_HZ = 16_000;
export const PCM_BYTES_PER_SAMPLE = 2;
