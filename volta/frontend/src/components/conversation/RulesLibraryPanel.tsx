"use client";

import { useCallback, useEffect, useState } from "react";

type RuleSetSummary = {
  id: string;
  name: string;
  description: string | null;
  version: number;
  is_active: boolean;
};

type Props = {
  httpBase: string;
  sessionId: string;
  onSessionIdChange: (id: string) => void;
};

export function RulesLibraryPanel({ httpBase, sessionId, onSessionIdChange }: Props) {
  const [sets, setSets] = useState<RuleSetSummary[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [jsonDraft, setJsonDraft] = useState(
    () =>
      `{\n  "name": "Demo policies",\n  "rules": [\n    {\n      "pattern": "password is",\n      "severity": "warn",\n      "priority": 10,\n      "explanation": "Avoid sharing credentials in conversation.",\n      "suggestion": "Remove or redact the credential."\n    }\n  ]\n}`,
  );
  const [activateRuleSetId, setActivateRuleSetId] = useState("");

  const base = httpBase.replace(/\/$/, "");

  const refresh = useCallback(async () => {
    setErr(null);
    try {
      const r = await fetch(`${base}/api/v1/rules`);
      if (!r.ok) throw new Error(await r.text());
      setSets((await r.json()) as RuleSetSummary[]);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "list failed");
    }
  }, [base]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const createFromJson = async () => {
    setBusy(true);
    setErr(null);
    try {
      const body = JSON.parse(jsonDraft) as { name?: string; rules?: unknown[] };
      const r = await fetch(`${base}/api/v1/rules`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Volta-Actor": "ui" },
        body: JSON.stringify({
          name: body.name || "Rule set",
          description: typeof body.description === "string" ? body.description : null,
          rules: Array.isArray(body.rules) ? body.rules : [],
        }),
      });
      if (!r.ok) throw new Error(await r.text());
      await refresh();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "create failed");
    } finally {
      setBusy(false);
    }
  };

  const activateForSession = async () => {
    if (!sessionId || !activateRuleSetId) {
      setErr("Set API session id and rule set id.");
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      const r = await fetch(`${base}/api/v1/sessions/${sessionId}/rules/activate`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Volta-Actor": "ui" },
        body: JSON.stringify({ rule_set_id: activateRuleSetId }),
      });
      if (!r.ok) throw new Error(await r.text());
    } catch (e) {
      setErr(e instanceof Error ? e.message : "activate failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section style={{ marginTop: "1.5rem" }}>
      <h2 style={{ fontSize: "1rem", margin: "0 0 0.5rem" }}>Rules library</h2>
      <p style={{ margin: "0 0 0.75rem", fontSize: 13, color: "var(--muted)" }}>
        Local-only rule sets. Activate sets per API session id (create a session via <code>POST /api/v1/sessions</code>).
      </p>
      <label style={{ display: "block", fontSize: 12, marginBottom: 4 }}>API session id</label>
      <input
        value={sessionId}
        onChange={(e) => onSessionIdChange(e.target.value)}
        placeholder="uuid"
        style={{ width: "100%", maxWidth: 420, marginBottom: "0.75rem" }}
      />
      {err ? <p style={{ color: "var(--danger)", fontSize: 13 }}>{err}</p> : null}
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.75rem" }}>
        <button type="button" disabled={busy} onClick={() => void refresh()}>
          Refresh list
        </button>
      </div>
      <ul style={{ margin: "0 0 1rem", paddingLeft: "1.1rem", fontSize: 13 }}>
        {sets.map((s) => (
          <li key={s.id}>
            <strong>{s.name}</strong> v{s.version} {s.is_active ? "" : "(inactive)"} — <code>{s.id}</code>
          </li>
        ))}
      </ul>
      <label style={{ display: "block", fontSize: 12 }}>Activate rule set id</label>
      <input
        value={activateRuleSetId}
        onChange={(e) => setActivateRuleSetId(e.target.value)}
        placeholder="rule set uuid"
        style={{ width: "100%", maxWidth: 420, marginBottom: "0.35rem" }}
      />
      <button type="button" disabled={busy} onClick={() => void activateForSession()}>
        Activate on session
      </button>
      <h3 style={{ fontSize: "0.9rem", margin: "1rem 0 0.35rem" }}>Create / replace from JSON</h3>
      <textarea
        value={jsonDraft}
        onChange={(e) => setJsonDraft(e.target.value)}
        rows={12}
        className="panel"
        style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }}
      />
      <button type="button" disabled={busy} style={{ marginTop: "0.5rem" }} onClick={() => void createFromJson()}>
        POST /rules
      </button>
    </section>
  );
}
