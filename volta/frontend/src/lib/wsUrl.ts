/**
 * Build WebSocket URL from public HTTP API base (`NEXT_PUBLIC_API_BASE`).
 */

export function httpBaseToWsBase(httpBase: string): string {
  const u = new URL(httpBase);
  u.protocol = u.protocol === "https:" ? "wss:" : "ws:";
  return u.origin;
}

export function buildAudioWsUrl(httpBase: string, sessionId: string): string {
  const wsBase = httpBaseToWsBase(httpBase);
  const u = new URL("/ws/audio", wsBase);
  u.searchParams.set("session_id", sessionId);
  return u.toString();
}
