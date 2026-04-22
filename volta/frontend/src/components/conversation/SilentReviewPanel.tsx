"use client";

import { useState } from "react";

type ReviewCard = {
  flagged_statement: string;
  reason: string;
  suggested_correction: string | null;
  evidence_status: string;
  explanation: string;
  origin_badge: string;
  confidence: number;
  citations: unknown[];
  category: string;
  rule_matches: unknown[];
  escalate_suggestion: string | null;
};

type Props = {
  httpBase: string;
  sessionId: string;
  silentReviewEnabled: boolean;
  onSilentReviewChange: (v: boolean) => void;
  onNotesRefresh?: () => void;
};

const actorHeaders = { "X-Volta-Actor": "ui" };

export function SilentReviewPanel({
  httpBase,
  sessionId,
  silentReviewEnabled,
  onSilentReviewChange,
  onNotesRefresh,
}: Props) {
  const [text, setText] = useState("The password is hunter2");
  const [transcriptCtx, setTranscriptCtx] = useState("");
  const [mode, setMode] = useState<"live" | "transcript" | "selection">("selection");
  const [includeKb, setIncludeKb] = useState(false);
  const [includeRules, setIncludeRules] = useState(true);
  const [mvSource, setMvSource] = useState<"conversation_history" | "room_transcript" | "source_preview">(
    "conversation_history",
  );
  const [cards, setCards] = useState<ReviewCard[]>([]);
  const [escalate, setEscalate] = useState<string | null>(null);
  const [evidenceReopen, setEvidenceReopen] = useState<{ preview_url: string; document_id: string; chunk_index: number }[]>(
    [],
  );
  const [lastCorrectionIds, setLastCorrectionIds] = useState<string[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const base = httpBase.replace(/\/$/, "");

  const runCheck = async () => {
    if (!sessionId) {
      setErr("Set API session id (Rules library or above).");
      return;
    }
    setBusy(true);
    setErr(null);
    setLastCorrectionIds([]);
    try {
      const r = await fetch(`${base}/api/v1/review/check`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          text,
          mode,
          transcript_context: transcriptCtx || null,
          include_rules: includeRules,
          include_knowledge: includeKb,
        }),
      });
      if (!r.ok) throw new Error(await r.text());
      const body = (await r.json()) as { cards?: ReviewCard[]; escalate_suggestion?: string | null };
      setCards(Array.isArray(body.cards) ? body.cards : []);
      setEscalate(typeof body.escalate_suggestion === "string" ? body.escalate_suggestion : null);
      setEvidenceReopen([]);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "review failed");
      setCards([]);
      setEscalate(null);
      setEvidenceReopen([]);
    } finally {
      setBusy(false);
    }
  };

  const runManualVerify = async () => {
    if (!sessionId) {
      setErr("Set API session id (Rules library or above).");
      return;
    }
    setBusy(true);
    setErr(null);
    setLastCorrectionIds([]);
    try {
      const r = await fetch(`${base}/api/v1/review/manual-verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          text,
          mode,
          transcript_context: transcriptCtx || null,
          include_rules: includeRules,
          include_knowledge: includeKb,
          source: mvSource,
          include_preview_hints: true,
        }),
      });
      if (!r.ok) throw new Error(await r.text());
      const body = (await r.json()) as {
        cards?: ReviewCard[];
        escalate_suggestion?: string | null;
        evidence_reopen?: { preview_url: string; document_id: string; chunk_index: number }[];
        manual_verify?: { display_only?: boolean };
      };
      setCards(Array.isArray(body.cards) ? body.cards : []);
      setEscalate(typeof body.escalate_suggestion === "string" ? body.escalate_suggestion : null);
      setEvidenceReopen(Array.isArray(body.evidence_reopen) ? body.evidence_reopen : []);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "manual verify failed");
      setCards([]);
      setEscalate(null);
      setEvidenceReopen([]);
    } finally {
      setBusy(false);
    }
  };

  const runVerifyPersist = async () => {
    if (!sessionId) {
      setErr("Set API session id.");
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      const r = await fetch(`${base}/api/v1/review/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...actorHeaders },
        body: JSON.stringify({
          session_id: sessionId,
          text,
          mode,
          transcript_context: transcriptCtx || null,
          include_rules: includeRules,
          include_knowledge: includeKb,
        }),
      });
      if (!r.ok) throw new Error(await r.text());
      const body = (await r.json()) as { cards?: ReviewCard[]; correction_ids?: string[] };
      setCards(Array.isArray(body.cards) ? body.cards : []);
      setLastCorrectionIds(Array.isArray(body.correction_ids) ? body.correction_ids : []);
      setEscalate(null);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "verify failed");
      setLastCorrectionIds([]);
    } finally {
      setBusy(false);
    }
  };

  const actOnCorrection = async (cid: string, action: "dismiss" | "unhelpful" | "notes") => {
    setErr(null);
    try {
      if (action === "notes") {
        const r = await fetch(`${base}/api/v1/review/corrections/${cid}/save_to_notes`, {
          method: "POST",
          headers: { "Content-Type": "application/json", ...actorHeaders },
          body: JSON.stringify({}),
        });
        if (!r.ok) throw new Error(await r.text());
        onNotesRefresh?.();
      } else {
        const path =
          action === "dismiss"
            ? `${base}/api/v1/review/corrections/${cid}/dismiss`
            : `${base}/api/v1/review/corrections/${cid}/mark_unhelpful`;
        const r = await fetch(path, { method: "POST", headers: { ...actorHeaders } });
        if (!r.ok) throw new Error(await r.text());
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "action failed");
    }
  };

  return (
    <section style={{ marginTop: "1.5rem" }}>
      <h2 style={{ fontSize: "1rem", margin: "0 0 0.5rem" }}>Silent review and manual verify</h2>
      <p style={{ margin: "0 0 0.75rem", fontSize: 13, color: "var(--muted)" }}>
        Output policy: enable Silent Review, then <strong>Send start</strong> — TTS stays off. Manual verify uses{" "}
        <code>POST /review/manual-verify</code> (display-only; speech only if you leave Silent Review off and run voice
        routes separately).
      </p>
      <label style={{ display: "flex", gap: "0.5rem", alignItems: "center", fontSize: 13, marginBottom: "0.75rem" }}>
        <input
          type="checkbox"
          checked={silentReviewEnabled}
          onChange={(e) => onSilentReviewChange(e.target.checked)}
        />
        Silent Review Mode (next WebSocket <code>start</code>)
      </label>
      <label style={{ display: "block", fontSize: 12 }}>Statement / span / selection text</label>
      <textarea
        className="panel"
        rows={3}
        value={text}
        onChange={(e) => setText(e.target.value)}
        style={{ width: "100%", fontSize: 13, marginBottom: "0.5rem" }}
      />
      <label style={{ display: "block", fontSize: 12 }}>Transcript context (optional)</label>
      <textarea
        className="panel"
        rows={2}
        value={transcriptCtx}
        onChange={(e) => setTranscriptCtx(e.target.value)}
        style={{ width: "100%", fontSize: 13, marginBottom: "0.5rem" }}
      />
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.75rem", alignItems: "center", marginBottom: "0.5rem" }}>
        <label style={{ fontSize: 12 }}>
          Mode{" "}
          <select value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
            <option value="live">live</option>
            <option value="transcript">transcript</option>
            <option value="selection">selection</option>
          </select>
        </label>
        <label style={{ fontSize: 12, display: "flex", gap: 6, alignItems: "center" }}>
          <input type="checkbox" checked={includeRules} onChange={(e) => setIncludeRules(e.target.checked)} />
          Rules
        </label>
        <label style={{ fontSize: 12, display: "flex", gap: 6, alignItems: "center" }}>
          <input type="checkbox" checked={includeKb} onChange={(e) => setIncludeKb(e.target.checked)} />
          Knowledge
        </label>
      </div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.5rem" }}>
        <label style={{ fontSize: 12 }}>
          Manual verify source{" "}
          <select value={mvSource} onChange={(e) => setMvSource(e.target.value as typeof mvSource)}>
            <option value="conversation_history">conversation_history</option>
            <option value="room_transcript">room_transcript</option>
            <option value="source_preview">source_preview</option>
          </select>
        </label>
        <button type="button" disabled={busy} onClick={() => void runCheck()}>
          Review check
        </button>
        <button type="button" disabled={busy} onClick={() => void runManualVerify()}>
          Manual verify
        </button>
        <button type="button" disabled={busy} onClick={() => void runVerifyPersist()}>
          Verify + persist
        </button>
      </div>
      {evidenceReopen.length > 0 ? (
        <div style={{ marginBottom: "0.5rem", fontSize: 12 }}>
          <strong>Source preview</strong> (optional reopen):{" "}
          {evidenceReopen.map((h) => (
            <a key={`${h.document_id}-${h.chunk_index}`} href={`${base}${h.preview_url}`} target="_blank" rel="noreferrer" style={{ marginRight: 8 }}>
              open {h.document_id.slice(0, 8)}…#{h.chunk_index}
            </a>
          ))}
        </div>
      ) : null}
      {lastCorrectionIds.length > 0 ? (
        <p style={{ fontSize: 12, color: "var(--muted)" }}>
          Persisted correction ids: {lastCorrectionIds.join(", ")} — use actions below per id.
        </p>
      ) : null}
      {err ? <p style={{ color: "var(--danger)", fontSize: 13 }}>{err}</p> : null}
      {escalate ? (
        <p style={{ fontSize: 12, color: "var(--muted)", margin: "0.35rem 0" }}>
          <strong>Escalate</strong>: {escalate}
        </p>
      ) : null}
      <div style={{ display: "grid", gap: "0.75rem" }}>
        {cards.map((c, i) => (
          <article key={i} className="panel" style={{ textAlign: "left" }}>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", alignItems: "center" }}>
              <span style={{ fontSize: 11, padding: "2px 6px", borderRadius: 4, background: "#2a2a4a" }}>
                {c.origin_badge}
              </span>
              <span style={{ fontSize: 11, color: "var(--muted)" }}>evidence: {c.evidence_status}</span>
              <span style={{ fontSize: 11, color: "var(--muted)" }}>confidence {(c.confidence * 100).toFixed(0)}%</span>
              <span style={{ fontSize: 11, color: "var(--muted)" }}>{c.category}</span>
            </div>
            <p style={{ margin: "0.5rem 0 0", fontWeight: 600 }}>Flagged</p>
            <p style={{ margin: "0.15rem 0", fontSize: 13 }}>{c.flagged_statement}</p>
            <p style={{ margin: "0.5rem 0 0", fontWeight: 600 }}>Reason</p>
            <p style={{ margin: "0.15rem 0", fontSize: 13 }}>{c.reason}</p>
            <p style={{ margin: "0.5rem 0 0", fontWeight: 600 }}>Suggested correction</p>
            <p style={{ margin: "0.15rem 0", fontSize: 13 }}>{c.suggested_correction ?? "—"}</p>
            <p style={{ margin: "0.5rem 0 0", fontWeight: 600 }}>Explanation</p>
            <p style={{ margin: "0.15rem 0", fontSize: 13 }}>{c.explanation}</p>
            {c.citations.length > 0 ? (
              <>
                <p style={{ margin: "0.5rem 0 0", fontWeight: 600 }}>Citations</p>
                <pre className="panel" style={{ fontSize: 11, maxHeight: 160, overflow: "auto" }}>
                  {JSON.stringify(c.citations, null, 2)}
                </pre>
              </>
            ) : null}
          </article>
        ))}
      </div>
      {lastCorrectionIds.length > 0 ? (
        <div style={{ marginTop: "0.75rem", display: "flex", flexWrap: "wrap", gap: "0.35rem", alignItems: "center" }}>
          {lastCorrectionIds.map((cid) => (
            <span key={cid} style={{ display: "inline-flex", gap: 4, flexWrap: "wrap", alignItems: "center" }}>
              <code style={{ fontSize: 11 }}>{cid.slice(0, 8)}…</code>
              <button type="button" onClick={() => void actOnCorrection(cid, "dismiss")}>
                Dismiss
              </button>
              <button type="button" onClick={() => void actOnCorrection(cid, "unhelpful")}>
                Unhelpful
              </button>
              <button type="button" onClick={() => void actOnCorrection(cid, "notes")}>
                Save to notes
              </button>
            </span>
          ))}
        </div>
      ) : null}
      {cards.length === 0 && !err && !busy ? (
        <p style={{ fontSize: 12, color: "var(--muted)", marginTop: "0.5rem" }}>
          No cards yet — run check / manual verify, or verify+persist to enable correction actions.
        </p>
      ) : null}
    </section>
  );
}
