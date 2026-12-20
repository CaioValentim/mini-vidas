"""Decodifica os MP3 da narração para PCM (44,1 kHz mono) e grava a duração de cada trecho.

Uso: python audio_prep.py <pasta da run>   ->  <run>/video/pcm/<hash>.npy e <run>/video/duracoes.json
"""
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np

SR = 44100
FF = imageio_ffmpeg.get_ffmpeg_exe()


def decode(mp3: Path) -> np.ndarray:
    raw = subprocess.run([FF, "-v", "error", "-i", str(mp3), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def main(run: Path) -> None:
    out = run / "video" / "pcm"
    out.mkdir(parents=True, exist_ok=True)
    dur = {}
    for mp3 in sorted((run / "audio").glob("*.mp3")):
        npy = out / f"{mp3.stem}.npy"
        if npy.exists():
            pcm = np.load(npy)
        else:
            pcm = decode(mp3)
            np.save(npy, pcm)
        dur[mp3.stem] = round(len(pcm) / SR, 3)
    (run / "video" / "duracoes.json").write_text(json.dumps(dur), encoding="utf-8")
    print(f"{len(dur)} trechos, {sum(dur.values()) / 60:.1f} minutos de narração")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
