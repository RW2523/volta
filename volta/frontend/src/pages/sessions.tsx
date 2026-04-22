"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

const httpBase = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

function hdr(): Record<string, string> {
  const a = typeof window !== "undefined" ? localStorage.getItem("voltaActor") || "operator" : "operator";
  return { "Content-Type": "application/json", "X-Volta-Actor": a };
}

type SessionRow = { id: string; title: string | null; turn_index: number; created_at: string };

export default function SessionsPage() {
  const [rows, setRows] = useState<SessionRow[]>([]);
  const [q, setQ] = useState("");
  const [sel, setSel] = useState<string | null>(null);
  const [bundle, setBundle] = useState<Record<string, unknown> | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const r = await fetch(`${httpBase}/api/v1/sessions?limit=100`);
    if (r.ok) setRows(await r.json());
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const loadDetail = async (id: string) => {
    setSel(id);
    const [tr, sm] = await Promise.all([
      fetch(`${httpBase}/api/v1/sessions/${id}/transcript${q ? `?q=${encodeURIComponent(q)}` : ""}`).then((r) =>
        r.json(),
      ),
      fetch(`${httpBase}/api/v1/sessions/${id}/summary`).then((r) => r.json()),
    ]);
    setBundle({ transcript: tr, summaries: sm });
  };

  const rename = async (id: string) => {
    const title = window.prompt("New title?");
    if (title == null) return;
    const r = await fetch(`${httpBase}/api/v1/sessions/${id}`, {
      method: "PATCH",
      headers: hdr(),
      body: JSON.stringify({ title }),
    });
    setMsg(r.ok ? "Renamed." : await r.text());
    void refresh();
  };

  const exportJson = async (id: string) => {
    const r = await fetch(`${httpBase}/api/v1/sessions/${id}/export`, { method: "POST", headers: hdr() });
    setMsg(r.ok ? `Export: ${JSON.stringify(await r.json())}` : await r.text());
  };

  const del = async (id: string) => {
    if (!window.confirm("Delete session?")) return;
    const r = await fetch(`${httpBase}/api/v1/sessions/${id}`, { method: "DELETE", headers: hdr() });
    setMsg(r.status === 204 ? "Deleted." : await r.text());
    setSel(null);
    setBundle(null);
    void refresh();
  };

  return (
    <main style={{ maxWidth: 900, margin: "0 auto", padding: "1.5rem 1rem 3rem" }}>
      <p>
        <Link href="/">← Home</Link>
      </p>
      <h1>Sessions</h1>
      <p style={{ color: "var(--muted)", fontSize: 14 }}>Phase 14 — list, transcript search, summaries, export, rename, delete.</p>

      <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "1rem" }}>
        <input className="input" placeholder="Search transcript…" value={q} onChange={(e) => setQ(e.target.value)} />
        <button type="button" className="btn secondary" onClick={() => sel && void loadDetail(sel)}>
          Search selected
        </button>
        <button type="button" className="btn secondary" onClick={() => void refresh()}>
          Refresh list
        </button>
      </div>

      <div style={{ marginTop: "1rem", display: "grid", gridTemplateColumns: "1fr 1.2fr", gap: "1rem" }}>
        <ul className="panel" style={{ margin: 0, padding: "0.5rem 0", listStyle: "none", maxHeight: 420, overflow: "auto" }}>
          {rows.map((s) => (
            <li key={s.id} style={{ padding: "0.35rem 0.5rem", borderBottom: "1px solid var(--border, #2a3548)" }}>
              <button type="button" className="btn secondary" style={{ fontSize: 12 }} onClick={() => void loadDetail(s.id)}>
                Open
              </button>{" "}
              <strong>{s.title || "(untitled)"}</strong>
              <div style={{ fontSize: 11, color: "var(--muted)" }}>{s.id}</div>
              <div style={{ marginTop: 4, display: "flex", gap: 4, flexWrap: "wrap" }}>
                <button type="button" className="btn secondary" style={{ fontSize: 11 }} onClick={() => void rename(s.id)}>
                  Rename
                </button>
                <button type="button" className="btn secondary" style={{ fontSize: 11 }} onClick={() => void exportJson(s.id)}>
                  Export
                </button>
                <button type="button" className="btn secondary" style={{ fontSize: 11 }} onClick={() => void del(s.id)}>
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
        <div className="panel" style={{ maxHeight: 480, overflow: "auto", fontSize: 13 }}>
          {bundle ? (
            <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>{JSON.stringify(bundle, null, 2)}</pre>
          ) : (
            <p style={{ color: "var(--muted)" }}>Select a session.</p>
          )}
        </div>
      </div>
      {msg ? <p style={{ marginTop: "1rem" }}>{msg}</p> : null}
    </main>
  );
}
