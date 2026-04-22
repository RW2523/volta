import type { ConnectionStatus, ServerJsonEvent, UiConversationPhase } from "@/lib/wsTypes";

/** Parsed citation / source chip from `response_citations` (Phase 9). */
export type CitationChip = Record<string, unknown>;

export type ConversationState = {
  connection: ConnectionStatus;
  /** Derived from server `state_change.primary` where possible */
  phase: UiConversationPhase;
  primary: string | null;
  muted: boolean;
  partialTranscript: string;
  finalTranscripts: string[];
  assistantStream: string;
  /** Long-form / evidence from `response_ui_detail` (not read aloud). */
  assistantUiDetail: string;
  lastCitationsJson: string | null;
  assistantCitations: CitationChip[];
  lastEvidenceClass: string | null;
  errors: string[];
  lastLatency: string | null;
  handRaisePending: boolean;
  roomSpeechArmed: boolean;
  roomLastUpdate: Record<string, unknown> | null;
};

export const initialConversationState: ConversationState = {
  connection: "disconnected",
  phase: "idle",
  primary: null,
  muted: false,
  partialTranscript: "",
  finalTranscripts: [],
  assistantStream: "",
  assistantUiDetail: "",
  lastCitationsJson: null,
  assistantCitations: [],
  lastEvidenceClass: null,
  errors: [],
  lastLatency: null,
  handRaisePending: false,
  roomSpeechArmed: false,
  roomLastUpdate: null,
};

function primaryToPhase(primary: string | null | undefined): UiConversationPhase {
  if (!primary) return "idle";
  const p = primary.toUpperCase();
  if (p === "SPEAKING") return "speaking";
  if (p === "GENERATING") return "generating";
  if (p === "PROCESSING" || p === "INTERRUPTED") return "processing";
  if (p === "LISTENING") return "listening";
  if (p === "ROOM_PASSIVE" || p === "ROOM_TRIGGERED") return "room_passive";
  return "idle";
}

export type WsReducerAction =
  | { type: "connection"; status: ConnectionStatus }
  | { type: "server_json"; event: ServerJsonEvent }
  | { type: "reset_transcripts" };

export function conversationReducer(
  state: ConversationState,
  action: WsReducerAction,
): ConversationState {
  switch (action.type) {
    case "connection":
      return { ...state, connection: action.status };
    case "reset_transcripts":
      return {
        ...state,
        partialTranscript: "",
        finalTranscripts: [],
        assistantStream: "",
        assistantUiDetail: "",
        lastCitationsJson: null,
        assistantCitations: [],
        lastEvidenceClass: null,
      };
    case "server_json": {
      const ev = action.event;
      const t = ev.type;
      if (t === "state_change") {
        const primary = typeof ev.primary === "string" ? ev.primary : state.primary;
        const muted = typeof ev.muted === "boolean" ? ev.muted : state.muted;
        const handRaisePending =
          typeof ev.hand_raise_pending === "boolean" ? ev.hand_raise_pending : state.handRaisePending;
        const roomSpeechArmed =
          typeof ev.room_speech_armed === "boolean" ? ev.room_speech_armed : state.roomSpeechArmed;
        return {
          ...state,
          primary,
          muted,
          phase: primaryToPhase(primary),
          handRaisePending,
          roomSpeechArmed,
        };
      }
      if (t === "transcript_partial") {
        const text = typeof ev.text === "string" ? ev.text : "";
        return { ...state, partialTranscript: text };
      }
      if (t === "transcript_final") {
        const text = typeof ev.text === "string" ? ev.text : "";
        return {
          ...state,
          finalTranscripts: [...state.finalTranscripts, text],
          partialTranscript: "",
        };
      }
      if (t === "response_start") {
        return {
          ...state,
          assistantStream: "",
          assistantUiDetail: "",
          lastCitationsJson: null,
          assistantCitations: [],
          lastEvidenceClass: null,
          phase: primaryToPhase(state.primary),
        };
      }
      if (t === "response_text") {
        const chunk = typeof ev.text === "string" ? ev.text : "";
        return {
          ...state,
          assistantStream: state.assistantStream + chunk,
          phase: primaryToPhase(state.primary),
        };
      }
      if (t === "response_ui_detail") {
        const chunk = typeof ev.text === "string" ? ev.text : "";
        return {
          ...state,
          assistantUiDetail: state.assistantUiDetail
            ? `${state.assistantUiDetail}\n\n${chunk}`
            : chunk,
        };
      }
      if (t === "response_citations") {
        const raw = Array.isArray(ev.citations) ? ev.citations : [];
        const ec =
          typeof (ev as { evidence_class?: unknown }).evidence_class === "string"
            ? (ev as { evidence_class: string }).evidence_class
            : null;
        return {
          ...state,
          lastCitationsJson: JSON.stringify(raw, null, 2),
          assistantCitations: raw as CitationChip[],
          lastEvidenceClass: ec,
        };
      }
      if (t === "response_complete") {
        return { ...state, phase: primaryToPhase(state.primary) };
      }
      if (t === "interrupted") {
        return {
          ...state,
          phase: "listening",
          assistantStream: "",
          assistantUiDetail: "",
          assistantCitations: [],
          lastEvidenceClass: null,
          lastCitationsJson: null,
        };
      }
      if (t === "latency_report") {
        const stage = typeof ev.stage === "string" ? ev.stage : "";
        const ms = typeof ev.ms === "number" ? ev.ms : 0;
        return { ...state, lastLatency: `${stage}: ${ms}ms` };
      }
      if (t === "error") {
        const msg = typeof ev.message === "string" ? ev.message : JSON.stringify(ev);
        return { ...state, errors: [...state.errors.slice(-19), msg] };
      }
      if (t === "room_update") {
        return { ...state, roomLastUpdate: { ...(ev as Record<string, unknown>) } };
      }
      return state;
    }
    default:
      return state;
  }
}
