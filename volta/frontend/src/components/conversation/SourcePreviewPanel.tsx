"use client";

import { useCallback, useEffect, useMemo, useState, type CSSProperties } from "react";

import type { CitationChip } from "@/lib/wsReducer";

export type PreviewPayload = {
  document_id: string;
  document_name: string;
  page_number: number | null;
  section_title: string | null;
  chunk_index: number;
  snippet: string | null;
  char_start: number | null;
  char_end: number | null;
  page_anchor: string | null;
  bbox: Record<string, unknown> | unknown[] | null;
  chunk_text: string;
  mime_type: string | null;
  file_view_url: string;
  fallback_highlight: Record<string, unknown>;
};

function citationRef(c: CitationChip): { document_id: string; chunk_index: number } | null {
  const did = c.document_id;
  const idx = c.chunk_index;
  if (typeof did === "string" && did.length > 0 && typeof idx === "number" && Number.isFinite(idx)) {
    return { document_id: did, chunk_index: idx };
  }
  return null;
}

function fileUrl(httpBase: string, path: string): string {
  const base = httpBase.replace(/\/$/, "");
  return `${base}${path.startsWith("/") ? path : `/${path}`}`;
}

function bboxOverlayStyle(
  bbox: Record<string, unknown> | unknown[] | null | undefined,
): CSSProperties | null {
  if (!bbox) return null;
  if (Array.isArray(bbox)) {
    const nums = bbox.filter((x): x is number => typeof x === "number" && Number.isFinite(x));
    if (nums.length >= 4) {
      const [x0, y0, x1, y1] = nums;
      const left = Math.min(x0!, x1!);
      const top = Math.min(y0!, y1!);
      const width = Math.abs(x1! - x0!);
      const height = Math.abs(y1! - y0!);
      return {
        position: "absolute",
        left: `${left * 100}%`,
        top: `${top * 100}%`,
        width: `${width * 100}%`,
        height: `${height * 100}%`,
        border: "2px solid rgba(255, 180, 0, 0.95)",
        boxSizing: "border-box",
        pointerEvents: "none",
        borderRadius: 4,
      };
    }
    return null;
  }
  const o = bbox as Record<string, unknown>;
  const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);
  const x = num(o.x);
  const y = num(o.y);
  const w = num(o.w) ?? num(o.width);
  const h = num(o.h) ?? num(o.height);
  if (x != null && y != null && w != null && h != null) {
    return {
      position: "absolute",
      left: `${x * 100}%`,
      top: `${y * 100}%`,
      width: `${w * 100}%`,
      height: `${h * 100}%`,
      border: "2px solid rgba(255, 180, 0, 0.95)",
      boxSizing: "border-box",
      pointerEvents: "none",
      borderRadius: 4,
    };
  }
  const x0 = num(o.x0);
  const y0 = num(o.y0);
  const x1 = num(o.x1);
  const y1 = num(o.y1);
  if (x0 != null && y0 != null && x1 != null && y1 != null) {
    const left = Math.min(x0, x1);
    const top = Math.min(y0, y1);
    const width = Math.abs(x1 - x0);
    const height = Math.abs(y1 - y0);
    return {
      position: "absolute",
      left: `${left * 100}%`,
      top: `${top * 100}%`,
      width: `${width * 100}%`,
      height: `${height * 100}%`,
      border: "2px solid rgba(255, 180, 0, 0.95)",
      boxSizing: "border-box",
      pointerEvents: "none",
      borderRadius: 4,
    };
  }
  return null;
}

function approximateBandStyle(mode: string | undefined): CSSProperties {
  const strong = mode === "approximate_text";
  return {
    position: "absolute",
    left: "5%",
    width: "90%",
    top: "32%",
    height: strong ? "22%" : "18%",
    border: strong ? "2px dashed rgba(0, 140, 255, 0.85)" : "2px dashed rgba(120, 120, 120, 0.65)",
    boxSizing: "border-box",
    pointerEvents: "none",
    borderRadius: 6,
    background: strong ? "rgba(0, 140, 255, 0.06)" : "rgba(120, 120, 120, 0.05)",
  };
}

function SnippetPane({
  chunkText,
  snippet,
  charStart,
  charEnd,
}: {
  chunkText: string;
  snippet: string | null;
  charStart: number | null;
  charEnd: number | null;
}) {
  const body = chunkText || "";
  const approx =
    typeof charStart === "number" &&
    typeof charEnd === "number" &&
    charStart >= 0 &&
    charEnd > charStart &&
    charEnd <= body.length;

  if (approx) {
    const before = body.slice(0, charStart);
    const mid = body.slice(charStart, charEnd);
    const after = body.slice(charEnd);
    return (
      <pre
        className="panel"
        style={{
          margin: 0,
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
          maxHeight: 360,
          overflow: "auto",
          fontSize: 12,
        }}
      >
        {before}
        <mark>{mid}</mark>
        {after}
      </pre>
    );
  }

  const sn = (snippet || "").trim();
  if (sn && body.includes(sn)) {
    const i = body.indexOf(sn);
    return (
      <pre
        className="panel"
        style={{
          margin: 0,
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
          maxHeight: 360,
          overflow: "auto",
          fontSize: 12,
        }}
      >
        {body.slice(0, i)}
        <mark>{sn}</mark>
        {body.slice(i + sn.length)}
      </pre>
    );
  }

  return (
    <div>
      {sn ? (
        <p style={{ fontSize: 12, marginTop: 0 }}>
          <strong>Snippet</strong>
        </p>
      ) : null}
      {sn ? (
        <pre
          className="panel"
          style={{ margin: "0 0 0.75rem", whiteSpace: "pre-wrap", fontSize: 12 }}
        >
          <mark>{sn}</mark>
        </pre>
      ) : null}
      <pre
        className="panel"
        style={{ margin: 0, whiteSpace: "pre-wrap", wordBreak: "break-word", maxHeight: 280, overflow: "auto", fontSize: 12 }}
      >
        {body || "—"}
      </pre>
    </div>
  );
}

type Props = {
  open: boolean;
  onClose: () => void;
  httpBase: string;
  citations: CitationChip[];
  citationIndex: number;
  onCitationIndexChange: (i: number) => void;
};

export function SourcePreviewPanel({
  open,
  onClose,
  httpBase,
  citations,
  citationIndex,
  onCitationIndexChange,
}: Props) {
  const [preview, setPreview] = useState<PreviewPayload | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const navigable = useMemo(() => {
    const idxs: number[] = [];
    citations.forEach((c, i) => {
      if (citationRef(c)) idxs.push(i);
    });
    return idxs;
  }, [citations]);

  const currentListPos = navigable.indexOf(citationIndex);
  const canPrev = currentListPos > 0;
  const canNext = currentListPos >= 0 && currentListPos < navigable.length - 1;

  const ref = useMemo(() => citationRef(citations[citationIndex] ?? {}), [citations, citationIndex]);

  const load = useCallback(async () => {
    if (!ref) {
      setPreview(null);
      setErr("This citation has no document_id / chunk_index for preview.");
      return;
    }
    setLoading(true);
    setErr(null);
    try {
      const url = `${httpBase.replace(/\/$/, "")}/api/v1/source-preview/${ref.document_id}/${ref.chunk_index}`;
      const r = await fetch(url);
      if (!r.ok) {
        const t = await r.text();
        setPreview(null);
        setErr(t || r.statusText);
        return;
      }
      setPreview((await r.json()) as PreviewPayload);
    } catch (e) {
      setPreview(null);
      setErr(e instanceof Error ? e.message : "fetch failed");
    } finally {
      setLoading(false);
    }
  }, [httpBase, ref]);

  useEffect(() => {
    if (!open) return;
    void load();
  }, [open, load]);

  if (!open) return null;

  const fh = preview?.fallback_highlight as { mode?: string; note?: string } | undefined;
  const fhMode = fh?.mode;
  const mime = (preview?.mime_type || "").toLowerCase();
  const isPdf = mime.includes("pdf");
  const page = preview?.page_number;
  const src =
    preview && ref
      ? `${fileUrl(httpBase, preview.file_view_url)}${isPdf && typeof page === "number" ? `#page=${page}` : ""}`
      : "";

  const overlayExact = preview ? bboxOverlayStyle(preview.bbox) : null;
  const overlayApprox =
    !overlayExact && fhMode && (fhMode === "approximate_text" || fhMode === "snippet_only")
      ? approximateBandStyle(fhMode)
      : null;

  const goPrev = () => {
    if (!canPrev) return;
    onCitationIndexChange(navigable[currentListPos - 1]!);
  };
  const goNext = () => {
    if (!canNext) return;
    onCitationIndexChange(navigable[currentListPos + 1]!);
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.45)",
        zIndex: 50,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "1rem",
      }}
    >
      <div
        className="panel"
        style={{
          maxWidth: 960,
          width: "100%",
          maxHeight: "92vh",
          overflow: "auto",
          background: "var(--panel-bg, #111)",
          borderColor: "var(--border, #333)",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem" }}>
          <h2 style={{ margin: 0, fontSize: "1.05rem" }}>Source preview</h2>
          <button type="button" onClick={onClose}>
            Close
          </button>
        </div>
        <p style={{ margin: "0.35rem 0 0", fontSize: 12, color: "var(--muted)" }}>
          Local file preview · highlighting is exact when bbox exists, otherwise approximate on-page band + snippet.
        </p>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginTop: "0.75rem" }}>
          <button type="button" onClick={goPrev} disabled={!canPrev}>
            Previous citation
          </button>
          <button type="button" onClick={goNext} disabled={!canNext}>
            Next citation
          </button>
          <span style={{ fontSize: 12, alignSelf: "center", color: "var(--muted)" }}>
            {navigable.length ? `Citation ${currentListPos + 1} / ${navigable.length}` : "No navigable citations"}
          </span>
        </div>

        {loading ? <p style={{ marginTop: "0.75rem" }}>Loading…</p> : null}
        {err ? (
          <p style={{ marginTop: "0.75rem", color: "var(--danger)" }} role="alert">
            {err}
          </p>
        ) : null}

        {preview ? (
          <div style={{ marginTop: "0.75rem", display: "grid", gap: "0.75rem", gridTemplateColumns: "minmax(0, 1fr) minmax(260px, 340px)" }}>
            <div>
              <div style={{ fontWeight: 600 }}>{preview.document_name}</div>
              <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 4 }}>
                {typeof preview.page_number === "number" ? `Page ${preview.page_number}` : "Page —"}
                {preview.section_title ? ` · ${preview.section_title}` : ""}
                {` · chunk #${preview.chunk_index}`}
              </div>
              {fh?.note ? (
                <p style={{ fontSize: 11, color: "var(--muted)", margin: "0.35rem 0 0" }}>
                  {fh.note}
                </p>
              ) : null}
              <div style={{ position: "relative", marginTop: "0.5rem", minHeight: 420, background: "#0a0a0a" }}>
                {src ? (
                  <iframe title="Document preview" src={src} style={{ width: "100%", height: 420, border: "none" }} />
                ) : (
                  <div style={{ padding: "1rem", color: "var(--muted)" }}>No preview URL</div>
                )}
                {(overlayExact || overlayApprox) && src ? (
                  <div style={{ position: "absolute", left: 0, top: 0, right: 0, height: 420, pointerEvents: "none" }}>
                    {overlayExact ? <div style={overlayExact} /> : null}
                    {!overlayExact && overlayApprox ? <div style={overlayApprox} /> : null}
                  </div>
                ) : null}
              </div>
            </div>
            <div>
              <h3 style={{ margin: "0 0 0.35rem", fontSize: "0.9rem" }}>Evidence snippet</h3>
              <SnippetPane
                chunkText={preview.chunk_text}
                snippet={preview.snippet}
                charStart={preview.char_start}
                charEnd={preview.char_end}
              />
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}

