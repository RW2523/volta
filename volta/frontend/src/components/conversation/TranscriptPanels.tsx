import type { CitationChip } from "@/lib/wsReducer";

type Props = {
  partial: string;
  finals: string[];
  assistant: string;
  /** Evidence / overflow from server (`response_ui_detail`), not read aloud. */
  assistantUiDetail: string;
  citationsJson: string | null;
  assistantCitations: CitationChip[];
  lastEvidenceClass: string | null;
  onCitationClick?: (citation: CitationChip, index: number) => void;
};

function chipLabel(c: CitationChip): string {
  const name = typeof c.document_name === "string" ? c.document_name : "Source";
  const page = typeof c.page_number === "number" ? `p.${c.page_number}` : "";
  const sec = typeof c.section_title === "string" && c.section_title ? ` · ${c.section_title}` : "";
  return `${name}${page ? ` · ${page}` : ""}${sec}`;
}

export function TranscriptPanels({
  partial,
  finals,
  assistant,
  assistantUiDetail,
  citationsJson,
  assistantCitations,
  lastEvidenceClass,
  onCitationClick,
}: Props) {
  return (
    <div style={{ display: "grid", gap: "1rem" }}>
      <section>
        <h3 style={{ margin: "0 0 0.35rem", fontSize: "0.95rem" }}>Partial transcript</h3>
        <pre className="panel">{partial || "—"}</pre>
      </section>
      <section>
        <h3 style={{ margin: "0 0 0.35rem", fontSize: "0.95rem" }}>Final turns</h3>
        <pre className="panel">
          {finals.length ? finals.map((t, i) => `${i + 1}. ${t}`).join("\n") : "—"}
        </pre>
      </section>
      <section>
        <h3 style={{ margin: "0 0 0.35rem", fontSize: "0.95rem" }}>Assistant (streamed)</h3>
        <pre className="panel">{assistant || "—"}</pre>
        {lastEvidenceClass ? (
          <p style={{ margin: "0.35rem 0 0", fontSize: 12, color: "var(--muted)" }}>
            Evidence: <strong>{lastEvidenceClass}</strong> (sources below; not read aloud as long citations)
          </p>
        ) : null}
        {assistantCitations.length > 0 ? (
          <div style={{ marginTop: "0.5rem", display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
            {assistantCitations.map((c, i) => {
              const snip = typeof c.snippet === "string" ? c.snippet : "";
              const conf = typeof c.confidence === "number" ? c.confidence : null;
              return (
                <button
                  key={`c-${i}`}
                  type="button"
                  className="panel"
                  onClick={() => onCitationClick?.(c, i)}
                  style={{
                    cursor: onCitationClick ? "pointer" : "default",
                    fontSize: 12,
                    textAlign: "left",
                    padding: "0.35rem 0.5rem",
                    borderRadius: 6,
                    maxWidth: 280,
                  }}
                  title={snip}
                >
                  <div style={{ fontWeight: 600 }}>{chipLabel(c)}</div>
                  {typeof c.chunk_index === "number" ? (
                    <div style={{ color: "var(--muted)" }}>chunk #{c.chunk_index}</div>
                  ) : null}
                  {conf != null ? (
                    <div style={{ color: "var(--muted)" }}>score {conf.toFixed(2)}</div>
                  ) : null}
                  {snip ? <div style={{ marginTop: 4, opacity: 0.9 }}>{snip.slice(0, 120)}</div> : null}
                </button>
              );
            })}
          </div>
        ) : null}
      </section>
      <section>
        <h3 style={{ margin: "0 0 0.35rem", fontSize: "0.95rem" }}>Detail for screen (not read aloud)</h3>
        <pre className="panel" style={{ maxHeight: 220, overflow: "auto" }}>
          {assistantUiDetail || "—"}
        </pre>
      </section>
      <section>
        <h3 style={{ margin: "0 0 0.35rem", fontSize: "0.95rem" }}>Citations (JSON)</h3>
        <pre className="panel">{citationsJson || "—"}</pre>
      </section>
    </div>
  );
}
