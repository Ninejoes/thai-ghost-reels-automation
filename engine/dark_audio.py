"""Voice narration and procedural dark ambient horror BGM synthesizer."""
from __future__ import annotations

import asyncio
import logging
import subprocess
import wave
from pathlib import Path

import edge_tts
import numpy as np

logger = logging.getLogger(__name__)


async def _edge_tts_save(text: str, out_mp3: Path, voice: str, rate: str, pitch: str) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def synthesize_ghost_beat_audio(
    text: str,
    out_wav: Path,
    work_dir: Path,
    voice: str = "th-TH-NiwatNeural",
    rate: str = "-2%",
    pitch: str = "-1Hz",
) -> Path:
    """Synthesizes natural warm male Thai storytelling narration to 48kHz stereo WAV."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_mp3 = work_dir / f"{out_wav.stem}.mp3"
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            asyncio.run(_edge_tts_save(text.strip(), tmp_mp3, voice=voice, rate=rate, pitch=pitch))
            if tmp_mp3.is_file() and tmp_mp3.stat().st_size > 1000:
                break
        except Exception as exc:
            last_exc = exc
            logger.warning("Edge-TTS attempt %d/3 failed (%s); retrying...", attempt + 1, exc)
            import time as _time
            _time.sleep(2 * (attempt + 1))
    else:
        raise RuntimeError(f"Edge-TTS failed after 3 attempts: {last_exc}")

    # Warm studio-mic EQ + subtle 18ms room ambience to remove harsh robotic TTS metallic resonance
    af_chain = (
        "highpass=f=75,"
        "equalizer=f=180:width_type=q:width=1.2:g=3.0,"
        "equalizer=f=3200:width_type=q:width=1.4:g=-3.5,"
        "lowpass=f=9500,"
        "aecho=0.8:0.88:18:0.12,"
        "loudnorm=I=-16:TP=-1.5:LRA=11"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(tmp_mp3),
            "-af", af_chain,
            "-ar", "48000", "-ac", "2",
            str(out_wav),
        ],
        check=True,
    )
    tmp_mp3.unlink(missing_ok=True)
    return out_wav


def generate_dark_ambient_bgm(duration_seconds: float, out_wav: Path, sample_rate: int = 48000) -> Path:
    """Procedurally synthesizes an eerie dark suspense ambient drone + heartbeat WAV."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    n_samples = int(max(5.0, duration_seconds) * sample_rate)
    t = np.linspace(0.0, duration_seconds, n_samples, dtype=np.float32)

    # Low ominous D-minor / tritone drone (D2=73.42Hz, A2=110Hz, F2=87.31Hz, G#2=103.83Hz)
    drone = (
        0.42 * np.sin(2.0 * np.pi * 73.42 * t)
        + 0.25 * np.sin(2.0 * np.pi * 110.0 * t + 0.4)
        + 0.18 * np.sin(2.0 * np.pi * 87.31 * t) * (0.5 + 0.5 * np.sin(2.0 * np.pi * 0.08 * t))
        + 0.14 * np.sin(2.0 * np.pi * 103.83 * t) * np.maximum(0.0, np.sin(2.0 * np.pi * 0.05 * t - 0.7))
    )

    # Slow eerie heartbeat thump every ~1.6s
    hb_phase = np.mod(t, 1.6)
    beat1 = np.exp(-38.0 * hb_phase) * np.sin(2.0 * np.pi * 48.0 * hb_phase)
    beat2 = np.exp(-44.0 * np.maximum(0.0, hb_phase - 0.26)) * (hb_phase > 0.26) * np.sin(2.0 * np.pi * 44.0 * np.maximum(0.0, hb_phase - 0.26))
    heartbeat = 0.28 * (beat1 + 0.65 * beat2)

    # Subtle cold wind / tape hiss texture
    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 0.015, size=n_samples).astype(np.float32)
    wind_mod = 0.4 + 0.6 * np.sin(2.0 * np.pi * 0.12 * t)

    left = 0.35 * (drone + heartbeat + noise * wind_mod)
    right = 0.35 * (drone * np.cos(0.03 * t) + heartbeat + np.roll(noise, 17) * wind_mod)

    # Fade in & fade out smoothly
    fade_len = min(int(1.5 * sample_rate), n_samples // 6)
    if fade_len > 0:
        fade_in = np.linspace(0.0, 1.0, fade_len, dtype=np.float32)
        fade_out = np.linspace(1.0, 0.0, fade_len, dtype=np.float32)
        left[:fade_len] *= fade_in
        right[:fade_len] *= fade_in
        left[-fade_len:] *= fade_out
        right[-fade_len:] *= fade_out

    stereo = np.stack([left, right], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return out_wav
