"use client";

import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import Link from "next/link";

import { ControlBar } from "@/components/conversation/ControlBar";
import { StateIndicator } from "@/components/conversation/StateIndicator";
import { useAudioSession } from "@/hooks/useAudioSession";
import { useVoltaSocket } from "@/hooks/useVoltaSocket";
import { conversationReducer, initialConversationState } from "@/lib/wsReducer";
import { buildAudioWsUrl } from "@/lib/wsUrl";

const httpBase = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

type RoomBundle = {
  rolling_summary_text: string;
  rolling_slices: { summary_type: string; body: Record<string, unknown>; created_at: string }[];
  suggestions: {
    id: string;
    category: string;
    title: string;
    body: string;
    confidence: number;
    status: string;
    created_at: string;
  }[];
  topics: { id: string; topic: string; confidence: number; created_at: string }[];
  action_items: { id: string; text: string; done: boolean; created_at: string }[];
};

export default function RoomPage() {
  const [state, dispatch] = useReducer(conversationReducer, initialConversationState);
  const [apiSessionId, setApiSessionId] = useState("");
  const [bundle, setBundle] = useState<RoomBundle | null>(null);
  const [manualText, setManualText] = useState("Briefly acknowledge the room.");
  const sendBinaryRef = useRef<(data: ArrayBuffer) => void>(() => {});

  const onPcm = useCallback((buf: ArrayBuffer) => {
    sendBinaryRef.current(buf);
  }, []);

  const audio = useAudioSession(onPcm);

  const wsUrl = useMemo(() => {
    if (!apiSessionId) return null;
    return buildAudioWsUrl(httpBase, apiSessionId);
  }, [apiSessionId]);

  const sock = useVoltaSocket(wsUrl, dispatch, audio.enqueueTtsPcm);

  useEffect(() => {
    sendBinaryRef.current = sock.sendBinary;
  }, [sock.sendBinary]);

  const fetchBundle = useCallback(async () => {
    if (!apiSessionId) return;
    const r = await fetch(`${httpBase}/api/v1/sessions/${apiSessionId}/room`);
    if (r.ok) {
      setBundle((await r.json()) as RoomBundle);
    }
  }, [apiSessionId]);

  useEffect(() => {
    void fetchBundle();
    const id = window.setInterval(() => void fetchBundle(), 4000);
    return () => clearInterval(id);
  }, [fetchBundle]);

  useEffect(() => {
    if (state.roomLastUpdate?.type === "room_update") {
      void fetchBundle();
    }
  }, [state.roomLastUpdate, fetchBundle]);

  const createSession = useCallback(async () => {
    const r = await fetch(`${httpBase}/api/v1/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "Room session" }),
    });
    if (!r.ok) return;
    const j = (await r.json()) as { id: string };
    setApiSessionId(j.id);
  }, []);

  const connected = state.connection === "connected";

  const handleDisconnect = useCallback(() => {
    audio.stopCapture();
    sock.disconnect();
  }, [audio, sock]);

  return (
    <main style={{ maxWidth: 920, margin: "0 auto", padding: "1.5rem 1rem 3rem" }}>
      <header style={{ marginBottom: "1.25rem" }}>
        <p style={{ margin: 0 }}>
          <Link href="/" style={{ color: "var(--accent, #3d8bfd)" }}>
            ← Home
          </Link>
          {" · "}
          <Link href="/conversation" style={{ color: "var(--accent, #3d8bfd)" }}>
            Conversation
          </Link>
        </p>
        <h1 style={{ margin: "0.5rem 0 0" }}>Room mode</h1>
        <p style={{ margin: "0.35rem 0 0", color: "var(--muted)", fontSize: 14 }}>
          Phase 13 — passive capture, rolling intel, explicit speak triggers only. Suggestions never auto-speak.
        </p>
      </header>

      <StateIndicator connection={state.connection} phase={state.phase} muted={state.muted} />

      <section className="panel" style={{ marginTop: "1rem", padding: "0.75rem 1rem", fontSize: 13 }}>
        <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "center" }}>
          <span>
            API session: <code>{apiSessionId || "—"}</code>
          </span>
          <button type="button" className="btn secondary" onClick={() => void createSession()}>
            Create session
          </button>
        </div>
        <p style={{ margin: "0.5rem 0 0", color: "var(--muted)" }}>
          Hand-raise pending: <strong>{state.handRaisePending ? "yes" : "no"}</strong>
          {" · "}
          Speech armed: <strong>{state.roomSpeechArmed ? "yes" : "no"}</strong>
        </p>
      </section>

      <div style={{ marginTop: "1rem" }}>
        <ControlBar
          connected={connected}
          capturing={audio.isCapturing}
          onConnect={sock.connect}
          onDisconnect={handleDisconnect}
          onMicStart={audio.startCapture}
          onMicStop={audio.stopCapture}
          onInterrupt={() => sock.sendJson({ type: "interrupt" })}
          onMute={() => sock.sendJson({ type: "mute" })}
          onUnmute={() => sock.sendJson({ type: "unmute" })}
          onSessionStart={() =>
            sock.sendJson({
              type: "start",
              session_id: apiSessionId || undefined,
              speech_output_allowed: true,
              room_mode_enabled: true,
              silent_review_enabled: false,
              rules_enabled: true,
              wake_phrase: "hey volta",
            })
          }
        />
      </div>

      {audio.error ? (
        <p style={{ color: "var(--danger)", marginTop: "0.75rem" }}>Audio: {audio.error}</p>
      ) : null}

      <section style={{ marginTop: "1.25rem" }} className="panel">
        <h2 style={{ fontSize: "1rem", margin: "0 0 0.5rem" }}>Trigger to speak</h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", alignItems: "flex-end" }}>
          <label style={{ flex: "1 1 220px" }}>
            Manual prompt
            <input
              className="input"
              style={{ width: "100%", marginTop: 4 }}
              value={manualText}
              onChange={(e) => setManualText(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn"
            disabled={!connected}
            onClick={() => sock.sendJson({ type: "room_manual_speak", text: manualText })}
          >
            Manual speak
          </button>
          <button
            type="button"
            className="btn secondary"
            disabled={!connected}
            onClick={() => sock.sendJson({ type: "hand_raise_request" })}
          >
            Hand raise
          </button>
          <button
            type="button"
            className="btn"
            disabled={!connected}
            onClick={() => sock.sendJson({ type: "hand_raise_approve" })}
          >
            Approve hand raise
          </button>
          <button
            type="button"
            className="btn secondary"
            disabled={!connected}
            onClick={() => sock.sendJson({ type: "hand_raise_reject" })}
          >
            Reject hand raise
          </button>
        </div>
      </section>

      <div style={{ marginTop: "1.25rem", display: "grid", gap: "1rem", gridTemplateColumns: "1fr 1fr" }}>
        <section className="panel">
          <h2 style={{ fontSize: "0.95rem", margin: "0 0 0.5rem" }}>Rolling transcript (finals)</h2>
          <ul style={{ margin: 0, paddingLeft: "1.1rem", fontSize: 13, maxHeight: 220, overflow: "auto" }}>
            {state.finalTranscripts.slice(-24).map((t, i) => (
              <li key={`${i}-${t.slice(0, 12)}`}>{t}</li>
            ))}
          </ul>
        </section>
        <section className="panel">
          <h2 style={{ fontSize: "0.95rem", margin: "0 0 0.5rem" }}>Rolling summary (stored slices)</h2>
          <pre
            style={{
              margin: 0,
              whiteSpace: "pre-wrap",
              fontSize: 12,
              maxHeight: 220,
              overflow: "auto",
              color: "var(--muted)",
            }}
          >
            {bundle?.rolling_summary_text || "—"}
          </pre>
        </section>
        <section className="panel">
          <h2 style={{ fontSize: "0.95rem", margin: "0 0 0.5rem" }}>Topics</h2>
          <ul style={{ margin: 0, paddingLeft: "1.1rem", fontSize: 13 }}>
            {(bundle?.topics ?? []).slice(0, 20).map((t) => (
              <li key={t.id}>
                {t.topic}{" "}
                <span style={{ color: "var(--muted)" }}>({(t.confidence * 100).toFixed(0)}%)</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="panel">
          <h2 style={{ fontSize: "0.95rem", margin: "0 0 0.5rem" }}>Action items</h2>
          <ul style={{ margin: 0, paddingLeft: "1.1rem", fontSize: 13 }}>
            {(bundle?.action_items ?? []).slice(0, 20).map((a) => (
              <li key={a.id}>{a.text}</li>
            ))}
          </ul>
        </section>
      </div>

      <section style={{ marginTop: "1.25rem" }} className="panel">
        <h2 style={{ fontSize: "0.95rem", margin: "0 0 0.5rem" }}>Suggestion queue (never auto-spoken)</h2>
        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {(bundle?.suggestions ?? []).slice(0, 30).map((s) => (
            <div
              key={s.id}
              style={{
                border: "1px solid var(--border, #2a3548)",
                borderRadius: 6,
                padding: "0.5rem 0.65rem",
                fontSize: 13,
                background: "var(--panel-2, rgba(0,0,0,0.15))",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
                <strong>{s.category.replace(/_/g, " ")}</strong>
                <span style={{ color: "var(--muted)", fontSize: 12 }}>
                  {(s.confidence * 100).toFixed(0)}% · {new Date(s.created_at).toLocaleTimeString()}
                </span>
              </div>
              <div style={{ marginTop: 4 }}>{s.title}</div>
              <div style={{ marginTop: 4, color: "var(--muted)", fontSize: 12 }}>{s.body.slice(0, 200)}</div>
              <button
                type="button"
                className="btn secondary"
                style={{ marginTop: 6, fontSize: 12 }}
                disabled={!connected}
                onClick={() => sock.sendJson({ type: "suggestion_speak_approve", suggestion_id: s.id })}
              >
                Approve speak (uses suggestion body as prompt)
              </button>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
