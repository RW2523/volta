/**
 * AudioWorklet: float input → int16 mono PCM for WebSocket transport.
 * Contract: 16-bit PCM, mono (`architecture.md` §6.3). Prefer AudioContext @ 16 kHz.
 */
class PcmCaptureProcessor extends AudioWorkletProcessor {
  process(inputs) {
    const input = inputs[0]?.[0];
    if (!input || input.length === 0) {
      return true;
    }
    const n = input.length;
    const out = new Int16Array(n);
    for (let i = 0; i < n; i++) {
      const s = Math.max(-1, Math.min(1, input[i]));
      out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    this.port.postMessage(out.buffer, [out.buffer]);
    return true;
  }
}

registerProcessor("pcm-capture", PcmCaptureProcessor);
