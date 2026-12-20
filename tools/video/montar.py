"""Junta o vídeo mudo, a narração (nos momentos gravados em narracao.json) e a música de fundo,
que abaixa sozinha enquanto a voz fala.

Uso: python montar.py <pasta video da run> [saida.mp4]
Precisa de: video_mudo.mp4, narracao.json, pcm/<hash>.npy (de audio_prep.py) e musica.wav.
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np

SR = 44100
FF = imageio_ffmpeg.get_ffmpeg_exe()


def main(vdir: Path, out: Path) -> None:
    nar = json.loads((vdir / "narracao.json").read_text(encoding="utf-8"))
    fps, frames = nar["fps"], nar["frames"]
    total = int(frames / fps * SR)
    # faixa da voz, escrita em sequência para não segurar 70 minutos na memória
    items = sorted((round(i["f"] / fps * SR), i["h"]) for i in nar["items"] if i["d"] > 0)
    voz = vdir / "narracao.wav"
    with wave.open(str(voz), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        pos = 0
        for start, h in items:
            pcm = np.load(vdir / "pcm" / f"{h}.npy")
            if start > pos:
                w.writeframes(np.zeros(start - pos, np.int16).tobytes())
                pos = start
            elif start < pos:  # não deveria acontecer (a página espera o fim do áudio)
                pcm = pcm[pos - start:]
            w.writeframes((np.clip(pcm * 1.05, -1, 1) * 32767).astype(np.int16).tobytes())
            pos += len(pcm)
        if total > pos:
            w.writeframes(np.zeros(total - pos, np.int16).tobytes())
    print(f"voz: {len(items)} trechos em {total / SR / 60:.1f} min")

    dur = frames / fps
    filt = (
        "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[v1][v2];"
        f"[2:a]volume=0.42,atrim=0:{dur:.2f},afade=t=in:d=3,afade=t=out:st={dur - 6:.2f}:d=6[m];"
        "[m][v1]sidechaincompress=threshold=0.015:ratio=5:attack=120:release=1200:makeup=1[md];"
        "[md][v2]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]"
    )
    subprocess.run([FF, "-y", "-v", "error", "-stats",
                    "-i", str(vdir / "video_mudo.mp4"), "-i", str(voz),
                    "-stream_loop", "-1", "-i", str(vdir / "musica.wav"),
                    "-filter_complex", filt, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                    "-t", f"{dur:.2f}", str(out)], check=True)
    voz.unlink()
    print(f"pronto: {out} ({out.stat().st_size / 1e6:.0f} MB, {dur / 60:.1f} min)")


if __name__ == "__main__":
    vd = Path(sys.argv[1])
    main(vd, Path(sys.argv[2]) if len(sys.argv) > 2 else vd / "O_Viajante_de_2026.mp4")
