"use client";

import { useCallback, useEffect, useState } from "react";

type NoteRow = {
  id: string;
  session_id: string;
  note_type: string;
  title: string;
  content: string;
  linked_citations: unknown[] | null;
  linked_correction_id: string | null;
  is_pinned: boolean;
  created_at: string;
  updated_at: string;
};

type ReopenPayload = {
  note: NoteRow;
  linked_correction: Record<string, unknown> | null;
  evidence_reopen: { document_id: string; chunk_index: number; preview_url: string }[];
};

type Props = {
  httpBase: string;
  sessionId: string;
  refreshKey?: number;
};

export function NotesPinnedPanel({ httpBase, sessionId, refreshKey = 0 }: Props) {
  const [notes, setNotes] = useState<NoteRow[]>([]);
  const [q, setQ] = useState("");
  const [pinnedOnly, setPinnedOnly] = useState(false);
  const [reopen, setReopen] = useState<ReopenPayload | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [title, setTitle] = useState("Pinned finding");
  const [content, setContent] = useState("");

  const base = httpBase.replace(/\/$/, "");

  const load = useCallback(async () => {
    if (!sessionId) {
      setNotes([]);
      return;
    }
    setErr(null);
    try {
      const qs = new URLSearchParams();
      if (q.trim()) qs.set("q", q.trim());
      if (pinnedOnly) qs.set("pinned_only", "true");
      const r = await fetch(`${base}/api/v1/sessions/${sessionId}/notes?${qs.toString()}`);
      if (!r.ok) throw new Error(await r.text());
      setNotes((await r.json()) as NoteRow[]);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "load failed");
      setNotes([]);
    }
  }, [base, sessionId, q, pinnedOnly]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  const fetchReopen = async (id: string) => {
    setErr(null);
    try {
      const r = await fetch(`${base}/api/v1/notes/${id}`);
      if (!r.ok) throw new Error(await r.text());
      setReopen((await r.json()) as ReopenPayload);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "reopen failed");
      setReopen(null);
    }
  };

  const createNote = async () => {
    if (!sessionId) {
      setErr("Set session id.");
      return;
    }
    setErr(null);
    try {
      const r = await fetch(`${base}/api/v1/sessions/${sessionId}/notes`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Volta-Actor": "ui" },
        body: JSON.stringify({
          note_type: "action_item",
          title,
          content,
          is_pinned: false,
        }),
      });
      if (!r.ok) throw new Error(await r.text());
      setTitle("Pinned finding");
      setContent("");
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "create failed");
    }
  };

  const togglePin = async (id: string, pin: boolean) => {
    try {
      const r = await fetch(`${base}/api/v1/notes/${id}/${pin ? "pin" : "unpin"}`, {
        method: "POST",
        headers: { "X-Volta-Actor": "ui" },
      });
      if (!r.ok) throw new Error(await r.text());
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "pin failed");
    }
  };

  return (
    <section style={{ marginTop: "1.5rem" }}>
      <h2 style={{ fontSize: "1rem", margin: "0 0 0.5rem" }}>Notes and pinned findings</h2>
      <p style={{ margin: "0 0 0.75rem", fontSize: 13, color: "var(--muted)" }}>
        Local-only notes per API session. Search title + content; reopen restores citations and preview links.
      </p>
      {!sessionId ? <p style={{ fontSize: 12, color: "var(--muted)" }}>Set API session id above.</p> : null}
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.5rem", alignItems: "center" }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search…" style={{ minWidth: 160 }} />
        <label style={{ fontSize: 12, display: "flex", gap: 6, alignItems: "center" }}>
          <input type="checkbox" checked={pinnedOnly} onChange={(e) => setPinnedOnly(e.target.checked)} />
          Pinned only
        </label>
        <button type="button" onClick={() => void load()}>
          Search / refresh
        </button>
      </div>
      {err ? <p style={{ color: "var(--danger)", fontSize: 13 }}>{err}</p> : null}
      <ul style={{ listStyle: "none", padding: 0, margin: "0 0 1rem" }}>
        {notes.map((n) => (
          <li key={n.id} className="panel" style={{ marginBottom: "0.5rem", textAlign: "left" }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", flexWrap: "wrap" }}>
              <strong>{n.title || "(untitled)"}</strong>
              <span style={{ fontSize: 11, color: "var(--muted)" }}>
                {n.is_pinned ? "pinned" : ""} · {n.note_type}
              </span>
            </div>
            <p style={{ fontSize: 12, margin: "0.25rem 0", opacity: 0.9 }}>{n.content.slice(0, 200)}{n.content.length > 200 ? "…" : ""}</p>
            <div style={{ display: "flex", gap: "0.35rem", flexWrap: "wrap" }}>
              <button type="button" onClick={() => void fetchReopen(n.id)}>
                Reopen (evidence)
              </button>
              <button type="button" onClick={() => void togglePin(n.id, !n.is_pinned)}>
                {n.is_pinned ? "Unpin" : "Pin"}
              </button>
            </div>
          </li>
        ))}
      </ul>
      <h3 style={{ fontSize: "0.9rem" }}>Quick add note</h3>
      <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Title" style={{ width: "100%", maxWidth: 400, marginBottom: 6 }} />
      <textarea className="panel" rows={3} value={content} onChange={(e) => setContent(e.target.value)} placeholder="Content" style={{ width: "100%", fontSize: 13 }} />
      <button type="button" style={{ marginTop: 6 }} onClick={() => void createNote()}>
        Create note
      </button>

      {reopen ? (
        <div
          role="dialog"
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.5)",
            zIndex: 60,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1rem",
          }}
        >
          <div className="panel" style={{ maxWidth: 640, width: "100%", maxHeight: "90vh", overflow: "auto" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h3 style={{ margin: 0 }}>Reopen: {reopen.note.title}</h3>
              <button type="button" onClick={() => setReopen(null)}>
                Close
              </button>
            </div>
            <pre style={{ fontSize: 11, whiteSpace: "pre-wrap" }}>{reopen.note.content}</pre>
            {reopen.linked_correction ? (
              <div style={{ marginTop: "0.5rem" }}>
                <strong>Linked correction</strong>
                <pre className="panel" style={{ fontSize: 11, maxHeight: 200, overflow: "auto" }}>
                  {JSON.stringify(reopen.linked_correction.payload, null, 2)}
                </pre>
              </div>
            ) : null}
            {reopen.evidence_reopen.length > 0 ? (
              <div style={{ marginTop: "0.5rem", fontSize: 12 }}>
                <strong>Evidence reopen</strong>
                <ul>
                  {reopen.evidence_reopen.map((h) => (
                    <li key={`${h.document_id}-${h.chunk_index}`}>
                      <a href={`${base}${h.preview_url}`} target="_blank" rel="noreferrer">
                        {h.preview_url}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}
    </section>
  );
}
