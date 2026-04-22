"""Audio transport contract (`architecture.md` §6.3, §10.2)."""

SAMPLE_RATE_HZ = 16_000
BYTES_PER_SAMPLE = 2  # int16 mono
CHANNELS = 1

# Typical browser capture frame ~128 samples @ 48kHz before resampling; server accepts any length.
MAX_MIC_FRAME_BYTES = 256 * 1024
