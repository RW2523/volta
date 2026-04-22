/**
 * Scaffold for mode switches (`mode_switch` over WebSocket in later phases).
 */
export function SettingsPanel() {
  return (
    <details style={{ marginTop: "1rem", maxWidth: 520 }}>
      <summary style={{ cursor: "pointer", color: "var(--muted)" }}>Settings / modes (scaffold)</summary>
      <div style={{ marginTop: "0.75rem", display: "grid", gap: "0.5rem" }}>
        <label>
          Conversation mode (UI only)
          <select disabled defaultValue="conversation">
            <option value="conversation">Conversation</option>
            <option value="room">Room (later)</option>
            <option value="knowledge">Knowledge (later)</option>
          </select>
        </label>
        <label>
          Silent review (UI only)
          <input type="checkbox" disabled />
        </label>
        <p style={{ margin: 0, fontSize: 12, color: "var(--muted)" }}>
          Wire these controls to <code>mode_switch</code> JSON once orchestration is enabled.
        </p>
      </div>
    </details>
  );
}
