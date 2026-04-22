import { useCallback, useEffect, useRef, type Dispatch } from "react";

import type { WsReducerAction } from "@/lib/wsReducer";
import type { ConnectionStatus, ServerJsonEvent } from "@/lib/wsTypes";

export type VoltaSocketControls = {
  connect: () => void;
  disconnect: () => void;
  sendJson: (payload: Record<string, unknown>) => void;
  sendBinary: (data: ArrayBuffer) => void;
};

export function useVoltaSocket(
  url: string | null,
  dispatch: Dispatch<WsReducerAction>,
  onTtsPcm?: (buf: ArrayBuffer) => void,
): VoltaSocketControls {
  const wsRef = useRef<WebSocket | null>(null);

  const disconnect = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
    dispatch({ type: "connection", status: "disconnected" });
  }, [dispatch]);

  const connect = useCallback(() => {
    if (!url || typeof window === "undefined") return;
    disconnect();
    dispatch({ type: "connection", status: "connecting" });
    const ws = new WebSocket(url);
    ws.binaryType = "arraybuffer";
    wsRef.current = ws;

    ws.onopen = () => {
      dispatch({ type: "connection", status: "connected" });
    };

    ws.onmessage = (ev) => {
      if (ev.data instanceof ArrayBuffer) {
        onTtsPcm?.(ev.data);
        return;
      }
      if (typeof ev.data === "string") {
        try {
          const parsed = JSON.parse(ev.data) as ServerJsonEvent;
          dispatch({ type: "server_json", event: parsed });
        } catch {
          dispatch({
            type: "server_json",
            event: { type: "error", message: "invalid JSON from server" },
          });
        }
      }
    };

    ws.onerror = () => {
      dispatch({ type: "connection", status: "error" });
    };

    ws.onclose = () => {
      dispatch({ type: "connection", status: "disconnected" });
      wsRef.current = null;
    };
  }, [url, disconnect, dispatch, onTtsPcm]);

  useEffect(() => () => disconnect(), [disconnect]);

  const sendJson = useCallback((payload: Record<string, unknown>) => {
    const w = wsRef.current;
    if (!w || w.readyState !== WebSocket.OPEN) return;
    w.send(JSON.stringify(payload));
  }, []);

  const sendBinary = useCallback((data: ArrayBuffer) => {
    const w = wsRef.current;
    if (!w || w.readyState !== WebSocket.OPEN) return;
    w.send(data);
  }, []);

  return { connect, disconnect, sendJson, sendBinary };
}
