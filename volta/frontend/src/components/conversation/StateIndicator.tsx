import type { ConnectionStatus, UiConversationPhase } from "@/lib/wsTypes";

type Props = {
  connection: ConnectionStatus;
  phase: UiConversationPhase;
  muted: boolean;
};

const phaseLabel: Record<UiConversationPhase, string> = {
  idle: "Idle",
  listening: "Listening",
  room_passive: "Room (passive listen)",
  processing: "Processing",
  generating: "Generating",
  speaking: "Speaking",
};

export function StateIndicator({ connection, phase, muted }: Props) {
  return (
    <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap", alignItems: "center" }}>
      <div>
        <label>Connection</label>
        <div style={{ fontWeight: 600 }}>{connection}</div>
      </div>
      <div>
        <label>Conversation</label>
        <div style={{ fontWeight: 600 }}>{phaseLabel[phase]}</div>
      </div>
      <div>
        <label>Mic</label>
        <div style={{ fontWeight: 600 }}>{muted ? "Muted" : "Unmuted"}</div>
      </div>
    </div>
  );
}
