"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

const httpBase = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

function actorHeader(): HeadersInit {
  const a = typeof window !== "undefined" ? localStorage.getItem("voltaActor") || "operator" : "operator";
  return { "X-Volta-Actor": a };
}

type Doc = {
  id: string;
  original_filename: string;
  status: string;
  chunk_count: number;
  size_bytes: number;
  error_message: string | null;
};

export default function KnowledgePage() {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async () => {
    const r = await fetch(`${httpBase}/api/v1/knowledge/documents?limit=100`);
    if (r.ok) setDocs(await r.json());
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const upload = async () => {
    const f = fileRef.current?.files?.[0];
    if (!f) {
      setMsg("Choose a file.");
      return;
    }
    const fd = new FormData();
    fd.append("file", f);
    const r = await fetch(`${httpBase}/api/v1/knowledge/upload`, { method: "POST", body: fd, headers: actorHeader() });
    setMsg(r.ok ? `Uploaded ${(await r.json()).id}` : await r.text());
    void refresh();
  };

  const reindex = async (id: string) => {
    const r = await fetch(`${httpBase}/api/v1/knowledge/documents/${id}/reindex`, {
      method: "POST",
      headers: actorHeader(),
    });
    setMsg(r.ok ? "Reindex started." : await r.text());
    void refresh();
  };

  const remove = async (id: string) => {
    if (!window.confirm("Delete document and vectors?")) return;
    const r = await fetch(`${httpBase}/api/v1/knowledge/documents/${id}`, { method: "DELETE", headers: actorHeader() });
    setMsg(r.status === 204 ? "Deleted." : await r.text());
    void refresh();
  };

  return (
    <main style={{ maxWidth: 880, margin: "0 auto", padding: "1.5rem 1rem 3rem" }}>
      <p>
        <Link href="/">← Home</Link>
      </p>
      <h1>Knowledge base</h1>
      <p style={{ color: "var(--muted)", fontSize: 14 }}>
        Phase 14 — upload (allowlisted types), ingestion status, reindex, delete, file preview URL.
      </p>

      <section className="panel" style={{ marginTop: "1rem" }}>
        <h2 style={{ fontSize: "1rem" }}>Upload</h2>
        <input ref={fileRef} type="file" accept=".pdf,.docx,.txt,.md,.markdown,.pptx" />
        <button type="button" className="btn" style={{ marginLeft: 8 }} onClick={() => void upload()}>
          Upload
        </button>
      </section>

      <section style={{ marginTop: "1rem" }}>
        <h2 style={{ fontSize: "1rem" }}>Documents</h2>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead>
            <tr>
              <th align="left">File</th>
              <th align="left">Status</th>
              <th align="left">Chunks</th>
              <th align="left">Actions</th>
            </tr>
          </thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.id}>
                <td style={{ padding: "0.35rem 0" }}>
                  {d.original_filename}
                  <div style={{ fontSize: 11, color: "var(--muted)" }}>{d.id}</div>
                  {d.error_message ? <div style={{ color: "var(--danger)" }}>{d.error_message}</div> : null}
                </td>
                <td>{d.status}</td>
                <td>{d.chunk_count}</td>
                <td>
                  <a href={`${httpBase}/api/v1/knowledge/documents/${d.id}/file`} target="_blank" rel="noreferrer">
                    Preview
                  </a>
                  {" · "}
                  <button type="button" className="btn secondary" style={{ fontSize: 11 }} onClick={() => void reindex(d.id)}>
                    Reindex
                  </button>
                  {" · "}
                  <button type="button" className="btn secondary" style={{ fontSize: 11 }} onClick={() => void remove(d.id)}>
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {msg ? <p style={{ marginTop: "1rem" }}>{msg}</p> : null}
    </main>
  );
}
