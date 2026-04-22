"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

const httpBase = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

type AppConfigBody = Record<string, unknown>;

function headers(): Record<string, string> {
  const actor = typeof window !== "undefined" ? localStorage.getItem("voltaActor") || "operator" : "operator";
  return { "Content-Type": "application/json", "X-Volta-Actor": actor };
}

export default function SettingsPage() {
  const [cfg, setCfg] = useState<AppConfigBody | null>(null);
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  const [metrics, setMetrics] = useState<Record<string, unknown> | null>(null);
  const [latency, setLatency] = useState<unknown[]>([]);
  const [actor, setActor] = useState("operator");
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [micId, setMicId] = useState("");
  const [spkId, setSpkId] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    const a = localStorage.getItem("voltaActor") || "operator";
    setActor(a);
  }, []);

  const load = useCallback(async () => {
    const [c, h, m, l] = await Promise.all([
      fetch(`${httpBase}/api/v1/config`).then((r) => r.json()),
      fetch(`${httpBase}/api/v1/health`).then((r) => r.json()),
      fetch(`${httpBase}/api/v1/metrics/summary`).then((r) => r.json()),
      fetch(`${httpBase}/api/v1/metrics/latency/persisted?limit=50`).then((r) => r.json()),
    ]);
    setCfg((c.body || c) as AppConfigBody);
    setHealth(h);
    setMetrics(m);
    setLatency(Array.isArray(l) ? l : []);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const saveActor = () => {
    localStorage.setItem("voltaActor", actor);
    setMsg("Actor label saved for API headers.");
  };

  const enumerate = async () => {
    try {
      await navigator.mediaDevices.getUserMedia({ audio: true });
      const all = await navigator.mediaDevices.enumerateDevices();
      setDevices(all);
    } catch {
      setMsg("Could not enumerate devices (permission or HTTPS).");
    }
  };

  const saveConfig = async (patch: Record<string, unknown>) => {
    const r = await fetch(`${httpBase}/api/v1/config`, {
      method: "PATCH",
      headers: headers(),
      body: JSON.stringify({ ...patch, mic_device_id: micId || null, speaker_device_id: spkId || null }),
    });
    if (!r.ok) {
      setMsg(await r.text());
      return;
    }
    const j = await r.json();
    setCfg(j.body as AppConfigBody);
    setMsg("Saved.");
  };

  if (!cfg) {
    return <main style={{ padding: "2rem" }}>Loading…</main>;
  }

  return (
    <main style={{ maxWidth: 720, margin: "0 auto", padding: "1.5rem 1rem 3rem" }}>
      <p>
        <Link href="/">← Home</Link>
      </p>
      <h1>Settings &amp; admin</h1>
      <p style={{ color: "var(--muted)", fontSize: 14 }}>
        Phase 14 — app config, health, latency samples, device hints (stored in app config), and actor header for
        sensitive API calls.
      </p>

      <section className="panel" style={{ marginTop: "1rem" }}>
        <h2 style={{ fontSize: "1rem" }}>API actor (X-Volta-Actor)</h2>
        <input className="input" value={actor} onChange={(e) => setActor(e.target.value)} style={{ width: "100%" }} />
        <button type="button" className="btn" style={{ marginTop: 8 }} onClick={saveActor}>
          Save actor label
        </button>
      </section>

      <section className="panel" style={{ marginTop: "1rem" }}>
        <h2 style={{ fontSize: "1rem" }}>Wake &amp; policies</h2>
        <label style={{ display: "block", marginTop: 8 }}>
          Wake phrase
          <input
            className="input"
            style={{ width: "100%" }}
            defaultValue={(cfg.wake_phrase as string) || ""}
            id="wake"
          />
        </label>
        <label style={{ display: "block", marginTop: 8 }}>
          Speech style
          <select className="input" id="speech" defaultValue={(cfg.speech_style as string) || "normal"}>
            <option value="concise">concise</option>
            <option value="normal">normal</option>
            <option value="detailed">detailed</option>
          </select>
        </label>
        <label style={{ display: "block", marginTop: 8 }}>
          Response policy
          <select className="input" id="policy" defaultValue={(cfg.response_policy as string) || "chat_first"}>
            <option value="chat_first">chat-first</option>
            <option value="rag_first">RAG-first</option>
            <option value="grounded_only">grounded-only</option>
          </select>
        </label>
        <label style={{ display: "block", marginTop: 8 }}>
          Silence threshold (ms)
          <input
            className="input"
            type="number"
            id="silence"
            defaultValue={String(cfg.silence_threshold_ms ?? 500)}
            min={50}
            max={30000}
          />
        </label>
        <label style={{ display: "block", marginTop: 8 }}>
          STT chunk (ms)
          <input
            className="input"
            type="number"
            id="chunk"
            defaultValue={String(cfg.stt_chunk_ms ?? 120)}
            min={20}
            max={5000}
          />
        </label>
        <label style={{ display: "flex", gap: 8, marginTop: 8, alignItems: "center" }}>
          <input type="checkbox" id="autosug" defaultChecked={cfg.auto_suggestions !== false} />
          Auto suggestions
        </label>
        <button
          type="button"
          className="btn"
          style={{ marginTop: 12 }}
          onClick={() => {
            const wake = (document.getElementById("wake") as HTMLInputElement).value;
            const speech = (document.getElementById("speech") as HTMLSelectElement).value;
            const policy = (document.getElementById("policy") as HTMLSelectElement).value;
            const silence = Number((document.getElementById("silence") as HTMLInputElement).value);
            const chunk = Number((document.getElementById("chunk") as HTMLInputElement).value);
            const auto = (document.getElementById("autosug") as HTMLInputElement).checked;
            void saveConfig({
              wake_phrase: wake || null,
              speech_style: speech,
              response_policy: policy,
              silence_threshold_ms: silence,
              stt_chunk_ms: chunk,
              auto_suggestions: auto,
            });
          }}
        >
          Save settings
        </button>
      </section>

      <section className="panel" style={{ marginTop: "1rem" }}>
        <h2 style={{ fontSize: "1rem" }}>Audio devices (browser)</h2>
        <button type="button" className="btn secondary" onClick={() => void enumerate()}>
          List devices
        </button>
        <label style={{ display: "block", marginTop: 8 }}>
          Mic
          <select className="input" style={{ width: "100%" }} value={micId} onChange={(e) => setMicId(e.target.value)}>
            <option value="">—</option>
            {devices.filter((d) => d.kind === "audioinput").map((d) => (
              <option key={d.deviceId} value={d.deviceId}>
                {d.label || d.deviceId}
              </option>
            ))}
          </select>
        </label>
        <label style={{ display: "block", marginTop: 8 }}>
          Speaker
          <select className="input" style={{ width: "100%" }} value={spkId} onChange={(e) => setSpkId(e.target.value)}>
            <option value="">—</option>
            {devices.filter((d) => d.kind === "audiooutput").map((d) => (
              <option key={d.deviceId} value={d.deviceId}>
                {d.label || d.deviceId}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="btn secondary" style={{ marginTop: 8 }} onClick={() => void saveConfig({})}>
          Persist device IDs to config
        </button>
      </section>

      <section className="panel" style={{ marginTop: "1rem" }}>
        <h2 style={{ fontSize: "1rem" }}>Service status</h2>
        <pre style={{ fontSize: 12, overflow: "auto", maxHeight: 200 }}>
          {JSON.stringify(health, null, 2)}
        </pre>
        <p style={{ fontSize: 12, color: "var(--muted)" }}>
          Overall: <strong>{String(health?.status)}</strong> — degraded paths still allow UI operation.
        </p>
      </section>

      <section className="panel" style={{ marginTop: "1rem" }}>
        <h2 style={{ fontSize: "1rem" }}>Metrics &amp; latency (persisted)</h2>
        <pre style={{ fontSize: 12, overflow: "auto", maxHeight: 120 }}>
          {JSON.stringify(metrics, null, 2)}
        </pre>
        <pre style={{ fontSize: 11, overflow: "auto", maxHeight: 180, marginTop: 8 }}>
          {JSON.stringify(latency.slice(0, 30), null, 2)}
        </pre>
      </section>

      {msg ? <p style={{ marginTop: "1rem", color: "var(--accent)" }}>{msg}</p> : null}
    </main>
  );
}
