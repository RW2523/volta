"use client";

import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";

import { ControlBar } from "@/components/conversation/ControlBar";
import { NotesPinnedPanel } from "@/components/conversation/NotesPinnedPanel";
import { RulesLibraryPanel } from "@/components/conversation/RulesLibraryPanel";
import { SettingsPanel } from "@/components/conversation/SettingsPanel";
import { SilentReviewPanel } from "@/components/conversation/SilentReviewPanel";
import { SourcePreviewPanel } from "@/components/conversation/SourcePreviewPanel";
import { StateIndicator } from "@/components/conversation/StateIndicator";
import { TranscriptPanels } from "@/components/conversation/TranscriptPanels";
import { useAudioSession } from "@/hooks/useAudioSession";
import { useVoltaSocket } from "@/hooks/useVoltaSocket";
import { conversationReducer, initialConversationState } from "@/lib/wsReducer";
import { buildAudioWsUrl } from "@/lib/wsUrl";

const httpBase = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

export default function ConversationPage() {
  const [state, dispatch] = useReducer(conversationReducer, initialConversationState);
  const [sourcePreviewOpen, setSourcePreviewOpen] = useState(false);
  const [sourcePreviewCitationIndex, setSourcePreviewCitationIndex] = useState(0);
  const [apiSessionId, setApiSessionId] = useState("");
  const [silentReviewEnabled, setSilentReviewEnabled] = useState(false);
  const [notesRefreshKey, setNotesRefreshKey] = useState(0);
  const sendBinaryRef = useRef<(data: ArrayBuffer) => void>(() => {});

  const onPcm = useCallback((buf: ArrayBuffer) => {
    sendBinaryRef.current(buf);
  }, []);

  const audio = useAudioSession(onPcm);

  const sessionId = useMemo(() => `web-${Math.random().toString(36).slice(2, 10)}`, []);
  const wsUrl = useMemo(() => buildAudioWsUrl(httpBase, sessionId), [sessionId]);

  const sock = useVoltaSocket(wsUrl, dispatch, audio.enqueueTtsPcm);

  useEffect(() => {
    sendBinaryRef.current = sock.sendBinary;
  }, [sock.sendBinary]);

  const connected = state.connection === "connected";

  const handleDisconnect = useCallback(() => {
    audio.stopCapture();
    sock.disconnect();
  }, [audio, sock]);

  const openSourcePreview = useCallback(
    (_citation: (typeof state.assistantCitations)[number], index: number) => {
      setSourcePreviewCitationIndex(index);
      setSourcePreviewOpen(true);
      sock.sendJson({ type: "mode_switch", source_preview_open: true });
    },
    [sock],
  );

  const closeSourcePreview = useCallback(() => {
    setSourcePreviewOpen(false);
    sock.sendJson({ type: "mode_switch", source_preview_open: false });
  }, [sock]);

  return (
    <main style={{ maxWidth: 880, margin: "0 auto", padding: "1.5rem 1rem 3rem" }}>
      <header style={{ marginBottom: "1.25rem" }}>
        <h1 style={{ margin: 0 }}>Conversation</h1>
        <p style={{ margin: "0.35rem 0 0", color: "var(--muted)", fontSize: 14 }}>
          Phase 12 — manual verify, correction feedback (dismiss / unhelpful / save to notes), notes and pinned
          findings with evidence-preserving reopen; builds on Phases 10–11.
        </p>
      </header>

      <StateIndicator connection={state.connection} phase={state.phase} muted={state.muted} />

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
              speech_output_allowed: true,
              silent_review_enabled: silentReviewEnabled,
              room_mode_enabled: false,
              rules_enabled: true,
            })
          }
        />
      </div>

      {audio.error ? (
        <p style={{ color: "var(--danger)", marginTop: "0.75rem" }}>Audio: {audio.error}</p>
      ) : null}

      {state.lastLatency ? (
        <p style={{ fontSize: 12, color: "var(--muted)", marginTop: "0.5rem" }}>
          Last ingest report: {state.lastLatency}
        </p>
      ) : null}

      <div style={{ marginTop: "1.5rem" }}>
        <TranscriptPanels
          partial={state.partialTranscript}
          finals={state.finalTranscripts}
          assistant={state.assistantStream}
          assistantUiDetail={state.assistantUiDetail}
          citationsJson={state.lastCitationsJson}
          assistantCitations={state.assistantCitations}
          lastEvidenceClass={state.lastEvidenceClass}
          onCitationClick={openSourcePreview}
        />
      </div>

      {state.errors.length > 0 ? (
        <section style={{ marginTop: "1rem" }}>
          <h3 style={{ fontSize: "0.95rem" }}>Errors</h3>
          <pre className="panel" style={{ borderColor: "var(--danger)" }}>
            {state.errors.join("\n")}
          </pre>
        </section>
      ) : null}

      <SettingsPanel />

      <RulesLibraryPanel httpBase={httpBase} sessionId={apiSessionId} onSessionIdChange={setApiSessionId} />

      <SilentReviewPanel
        httpBase={httpBase}
        sessionId={apiSessionId}
        silentReviewEnabled={silentReviewEnabled}
        onSilentReviewChange={setSilentReviewEnabled}
        onNotesRefresh={() => setNotesRefreshKey((k) => k + 1)}
      />

      <NotesPinnedPanel httpBase={httpBase} sessionId={apiSessionId} refreshKey={notesRefreshKey} />

      <SourcePreviewPanel
        open={sourcePreviewOpen}
        onClose={closeSourcePreview}
        httpBase={httpBase}
        citations={state.assistantCitations}
        citationIndex={sourcePreviewCitationIndex}
        onCitationIndexChange={setSourcePreviewCitationIndex}
      />
    </main>
  );
}
