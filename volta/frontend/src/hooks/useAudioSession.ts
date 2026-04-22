import { useCallback, useRef, useState } from "react";

import { SAMPLE_RATE_HZ } from "@/lib/wsTypes";

const WORKLET_PATH = "/audio/pcm-capture.worklet.js";

export type AudioSession = {
  isCapturing: boolean;
  error: string | null;
  /** Start mic capture → AudioWorklet → `onPcmFrame` (int16 mono little-endian). */
  startCapture: () => Promise<void>;
  stopCapture: () => void;
  /** TTS playback hook (Phase 4+): queue PCM from server binary frames. */
  enqueueTtsPcm: (_pcm: ArrayBuffer) => void;
};

/**
 * Web Audio scaffold: AudioWorklet capture at `SAMPLE_RATE_HZ` when the browser honors it.
 */
export function useAudioSession(onPcmFrame: (pcm: ArrayBuffer) => void): AudioSession {
  const [isCapturing, setIsCapturing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ctxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const workletRef = useRef<AudioWorkletNode | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const silentGainRef = useRef<GainNode | null>(null);

  const stopCapture = useCallback(() => {
    workletRef.current?.port.close();
    workletRef.current?.disconnect();
    sourceRef.current?.disconnect();
    silentGainRef.current?.disconnect();
    streamRef.current?.getTracks().forEach((t) => t.stop());
    ctxRef.current?.close().catch(() => undefined);
    workletRef.current = null;
    sourceRef.current = null;
    silentGainRef.current = null;
    streamRef.current = null;
    ctxRef.current = null;
    setIsCapturing(false);
  }, []);

  const startCapture = useCallback(async () => {
    setError(null);
    stopCapture();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        },
        video: false,
      });
      const ctx = new AudioContext({ sampleRate: SAMPLE_RATE_HZ });
      await ctx.audioWorklet.addModule(WORKLET_PATH);
      const node = new AudioWorkletNode(ctx, "pcm-capture");
      node.port.onmessage = (ev: MessageEvent<ArrayBuffer>) => {
        if (ev.data instanceof ArrayBuffer) {
          onPcmFrame(ev.data);
        }
      };
      const source = ctx.createMediaStreamSource(stream);
      const gain = ctx.createGain();
      gain.gain.value = 0;
      source.connect(node);
      node.connect(gain);
      gain.connect(ctx.destination);

      ctxRef.current = ctx;
      streamRef.current = stream;
      workletRef.current = node;
      sourceRef.current = source;
      silentGainRef.current = gain;
      setIsCapturing(true);
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(msg);
      stopCapture();
    }
  }, [onPcmFrame, stopCapture]);

  const enqueueTtsPcm = useCallback((_pcm: ArrayBuffer) => {
    // Intentionally empty: server binary TTS + WebAudio playback in a later phase.
  }, []);

  return {
    isCapturing,
    error,
    startCapture,
    stopCapture,
    enqueueTtsPcm,
  };
}
