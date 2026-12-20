"""Gera uma música de fundo medieval original (alaúde, bordão, flauta doce e tambor) que dá a volta sem emenda.

Uso: python musica.py <saida.wav> [semente]
A peça é em ré dórico, 3/4, ~80 bpm, com seções A B C A' B' e volta para o começo.
"""
import sys
import wave

import numpy as np

SR = 44100
BPM = 80
BEAT = 60 / BPM
BAR = 3 * BEAT
rng = np.random.default_rng(int(sys.argv[2]) if len(sys.argv) > 2 else 1326)


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


# ---------------------------------------------------------------- instrumentos
_pluck_cache = {}


def pluck(f, dur=2.6, bright=0.5):
    """Alaúde: Karplus-Strong (corda dedilhada)."""
    key = (round(f, 2), dur, bright)
    if key in _pluck_cache:
        return _pluck_cache[key]
    n = int(SR * dur)
    p = int(SR / f)
    y = np.zeros(n + p, dtype=np.float64)
    burst = rng.uniform(-1, 1, p)
    # suaviza o ruído inicial (som menos metálico)
    for _ in range(int(3 - bright * 2)):
        burst = 0.5 * (burst + np.roll(burst, 1))
    y[:p] = burst
    decay = 0.996
    i = p
    while i < n + p:
        j = min(i + p, n + p)
        seg = y[i - p:j - p]
        prev = y[i - p - 1:j - p - 1] if i - p - 1 >= 0 else np.concatenate(([0.0], y[i - p:j - p - 1]))
        y[i:j] = decay * 0.5 * (seg + prev[:len(seg)])
        i = j
    out = y[p:]
    out *= np.linspace(1, 0, len(out)) ** 0.3
    out /= np.max(np.abs(out)) + 1e-9
    _pluck_cache[key] = out
    return out


def flute(f, dur):
    """Flauta doce: seno com 2º e 3º harmônicos, sopro e vibrato."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t / 0.35, 0, 1)
    ph = 2 * np.pi * f * np.cumsum(vib) / SR
    y = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    y += 0.03 * rng.standard_normal(n) * np.exp(-t * 18)  # sopro do ataque
    env = np.minimum(1, t / 0.06) * np.minimum(1, (dur - t) / 0.12).clip(0, 1)
    return y * env


def drone(f, dur):
    """Bordão de sanfona: dente de serra filtrado, com leve batimento."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for k in range(1, 9):
        y += np.sin(2 * np.pi * f * k * t * (1 + 0.0007 * (k % 2))) / k ** 1.6
    return y * (0.85 + 0.15 * np.sin(2 * np.pi * 0.11 * t))


def drum(strong):
    """Tambor de moldura (bendir): batida grave mais pele."""
    n = int(SR * 0.6)
    t = np.arange(n) / SR
    f = 95 * np.exp(-t * 6) + 55
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
    skin = rng.standard_normal(n) * np.exp(-t * 45) * 0.25
    return (body + skin) * (1.0 if strong else 0.45)


# ---------------------------------------------------------------- harmonia
D, E, F, G, A, B, C = 50, 52, 53, 55, 57, 59, 48  # D3 etc. (C3 = 48)
CHORDS = {
    "Dm": [50, 57, 62, 65], "C": [48, 55, 60, 64], "Am": [45, 52, 57, 60],
    "F": [41, 53, 57, 60], "G": [43, 50, 55, 59], "Em": [40, 52, 55, 59],
}
PROG_A = ["Dm", "Dm", "C", "C", "Dm", "Am", "Dm", "Dm"] * 2
PROG_B = ["F", "C", "Dm", "Dm", "F", "G", "Am", "Am", "Dm", "C", "F", "C", "Dm", "Am", "Dm", "Dm"]
PROG_C = ["Dm", "G", "Dm", "C", "F", "C", "Am", "Dm"] * 2
DORIAN = [62, 64, 65, 67, 69, 71, 72, 74, 76, 77]  # D4..F5


def melody(prog):
    """Melodia simples: notas do acorde nos tempos fortes, passagens no meio."""
    notes = []
    cur = 69
    for bi, ch in enumerate(prog):
        tones = [n for n in DORIAN if (n - CHORDS[ch][1]) % 12 in [(x - CHORDS[ch][1]) % 12 for x in CHORDS[ch]]]
        target = min(tones, key=lambda n: abs(n - cur) + rng.uniform(0, 3))
        pat = rng.choice(["long", "two", "three", "dot"], p=[0.25, 0.3, 0.3, 0.15]) if bi % 8 != 7 else "long"
        t0 = bi * BAR
        if pat == "long":
            notes.append((t0, BAR * 0.98, target))
        elif pat == "two":
            notes.append((t0, BEAT * 2, target))
            nxt = DORIAN[max(0, min(len(DORIAN) - 1, DORIAN.index(target) + rng.choice([-1, 1])))]
            notes.append((t0 + 2 * BEAT, BEAT, nxt))
            target = nxt
        elif pat == "three":
            idx = DORIAN.index(target)
            step = rng.choice([-1, 1])
            for k in range(3):
                n = DORIAN[max(0, min(len(DORIAN) - 1, idx + k * step))]
                notes.append((t0 + k * BEAT, BEAT, n))
            target = n
        else:
            notes.append((t0, BEAT * 1.5, target))
            nxt = DORIAN[max(0, min(len(DORIAN) - 1, DORIAN.index(target) - 1))]
            notes.append((t0 + 1.5 * BEAT, BEAT * 1.5, nxt))
            target = nxt
        cur = target
    return notes


# ---------------------------------------------------------------- arranjo
SECTIONS = [  # (progressão, alaúde, bordão, flauta, tambor, volume)
    (PROG_A, "arp", True, False, False, 0.9),
    (PROG_B, "arp", True, True, False, 1.0),
    (PROG_C, "strum", True, True, True, 1.0),
    (PROG_A, "sparse", True, False, False, 0.8),
    (PROG_B, "arp", True, True, True, 1.0),
    (PROG_A, "arp", True, False, False, 0.85),
]
total_bars = sum(len(s[0]) for s in SECTIONS)
TOTAL = total_bars * BAR
N = int(TOTAL * SR) + SR * 3
L = np.zeros((2, N))


def add(buf, start, sig, gain, pan):
    i = int(start * SR)
    j = min(N, i + len(sig))
    if j <= i:
        return
    s = sig[:j - i] * gain
    L[0, i:j] += s * (1 - pan) ** 0.5
    L[1, i:j] += s * (1 + pan) ** 0.5 / 1.0


t = 0.0
for prog, lute, dr, fl, dm, vol in SECTIONS:
    for bi, ch in enumerate(prog):
        notes = CHORDS[ch]
        bt = t + bi * BAR
        hum = lambda: rng.uniform(-0.012, 0.012)
        if lute == "arp":
            seq = [notes[0], notes[1], notes[2], notes[3], notes[2], notes[1]]
            for k, n in enumerate(seq):
                add(L, bt + k * BEAT / 2 + hum(), pluck(midi(n + 12 if k else n)), 0.22 * vol * (1.15 if k == 0 else 0.85), -0.25)
        elif lute == "strum":
            for b in range(3):
                for k, n in enumerate(notes):
                    add(L, bt + b * BEAT + k * 0.018 + hum(), pluck(midi(n + 12), bright=0.8), 0.13 * vol * (1.2 if b == 0 else 0.8), -0.25)
        else:
            add(L, bt + hum(), pluck(midi(notes[0])), 0.25 * vol, -0.25)
            add(L, bt + 1.5 * BEAT + hum(), pluck(midi(notes[2] + 12)), 0.16 * vol, -0.25)
        if dm:
            add(L, bt, drum(True), 0.32 * vol, 0.1)
            add(L, bt + 2 * BEAT, drum(False), 0.32 * vol, 0.1)
            add(L, bt + 2.5 * BEAT, drum(False), 0.22 * vol, 0.1)
    if dr:
        dur = len(prog) * BAR
        dn = drone(midi(38), dur) + 0.6 * drone(midi(45), dur)
        fade = np.minimum(1, np.minimum(np.arange(len(dn)) / (SR * 2), (len(dn) - np.arange(len(dn))) / (SR * 2)))
        add(L, t, dn * fade, 0.028 * vol, 0.0)
    if fl:
        for st, du, n in melody(prog):
            add(L, t + st, flute(midi(n), du), 0.085 * vol, 0.3)
    t += len(prog) * BAR

# volta sem emenda: o rabo das notas que passa do fim entra no começo
tail = L[:, int(TOTAL * SR):].copy()
L = L[:, :int(TOTAL * SR)]
L[:, :tail.shape[1]] += tail

# reverberação de salão (IR de ruído decaindo), circular para não quebrar a volta
ir_n = int(SR * 2.2)
ir_t = np.arange(ir_n) / SR
for ch in range(2):
    ir = rng.standard_normal(ir_n) * np.exp(-ir_t * 3.2)
    ir[:int(SR * 0.012)] = 0
    ir /= np.sqrt(np.sum(ir ** 2))
    wet = np.fft.irfft(np.fft.rfft(L[ch]) * np.fft.rfft(ir, len(L[ch])), len(L[ch]))
    L[ch] = L[ch] + 0.35 * wet

# passa-baixa suave (corte em 5 kHz) para a música ficar de fundo
for ch in range(2):
    x = L[ch]
    H = 1 / np.sqrt(1 + (np.fft.rfftfreq(len(x), 1 / SR) / 5000) ** 4)
    L[ch] = np.fft.irfft(np.fft.rfft(x) * H, len(x))

L /= np.max(np.abs(L)) / 0.8
pcm = (L.T * 32767).astype(np.int16)
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(f"música: {TOTAL / 60:.1f} min, {total_bars} compassos")
