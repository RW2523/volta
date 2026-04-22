type Props = {
  connected: boolean;
  capturing: boolean;
  onConnect: () => void;
  onDisconnect: () => void;
  onMicStart: () => void;
  onMicStop: () => void;
  onInterrupt: () => void;
  onMute: () => void;
  onUnmute: () => void;
  onSessionStart: () => void;
};

export function ControlBar({
  connected,
  capturing,
  onConnect,
  onDisconnect,
  onMicStart,
  onMicStop,
  onInterrupt,
  onMute,
  onUnmute,
  onSessionStart,
}: Props) {
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", alignItems: "center" }}>
      {!connected ? (
        <button type="button" className="primary" onClick={onConnect}>
          Connect socket
        </button>
      ) : (
        <button type="button" onClick={onDisconnect}>
          Disconnect
        </button>
      )}
      <button type="button" className="primary" disabled={!connected} onClick={onSessionStart}>
        Send start
      </button>
      {!capturing ? (
        <button type="button" disabled={!connected} onClick={onMicStart}>
          Mic on
        </button>
      ) : (
        <button type="button" onClick={onMicStop}>
          Mic off
        </button>
      )}
      <button type="button" className="danger" disabled={!connected} onClick={onInterrupt}>
        Interrupt
      </button>
      <button type="button" disabled={!connected} onClick={onMute}>
        Mute
      </button>
      <button type="button" disabled={!connected} onClick={onUnmute}>
        Unmute
      </button>
    </div>
  );
}
