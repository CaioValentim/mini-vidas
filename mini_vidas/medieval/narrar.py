"""Gera a narração da história em MP3 com uma voz da ElevenLabs (por exemplo, a sua voz clonada).

Uso (no PowerShell, dentro da pasta mini-vidas):
    $env:ELEVENLABS_API_KEY = "<sua chave>"
    $env:ELEVENLABS_VOICE_ID = "<id da sua voz>"
    python run.py narrar --seed 7 --estimar      # só conta os caracteres, não gasta créditos
    python run.py narrar --seed 7                # gera os MP3 em runs/aldeia_seed7/audio/

Por padrão só o narrador é gravado; o diário de Daniel fica com a voz masculina do navegador.
Para gravar o diário também: --com-diario (e, se quiser outra voz, ELEVENLABS_VOICE_ID_DANIEL).

Cada trecho narrado vira audio/<hash>.mp3, e audio/manifest.json diz ao player qual arquivo toca cada
texto. O hash é o mesmo que o player calcula (FNV-1a sobre as unidades UTF-16 do texto), então só os
trechos cujo texto mudou precisam ser gerados de novo. Arquivos já gerados nunca são pedidos outra vez.
"""
from __future__ import annotations

import json
import os
import struct
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"
MODELO = "eleven_multilingual_v2"


def fnv(text: str) -> str:
    b = text.encode("utf-16-le")
    h = 0x811C9DC5
    for (cu,) in struct.iter_unpack("<H", b):
        h ^= cu
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def trechos(dados: dict, diario: bool = False) -> list[tuple[str, str]]:
    """(quem, texto) do que vai ser gravado: eventos com nar=1 e, se pedido, o diário de Daniel."""
    out, vistos = [], set()
    for e in dados["events"]:
        if e.get("nar") and e["x"] not in vistos:
            vistos.add(e["x"])
            out.append(("n", e["x"]))
    for d in (dados["diary"] if diario else []):
        if d["x"] not in vistos:
            vistos.add(d["x"])
            out.append(("d", d["x"]))
    return out


def _tts(texto: str, voz: str, chave: str) -> bytes:
    corpo = json.dumps({
        "text": texto, "model_id": MODELO,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.85, "style": 0.0, "use_speaker_boost": True},
    }).encode("utf-8")
    req = urllib.request.Request(API.format(voice=voz), data=corpo, method="POST", headers={
        "xi-api-key": chave, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def narrar(run_dir: Path, estimar: bool = False, limite: int | None = None, diario: bool = False) -> int:
    dados = json.loads((run_dir / "dados.json").read_text(encoding="utf-8"))
    itens = trechos(dados, diario)
    pasta = run_dir / "audio"
    manifesto_path = pasta / "manifest.json"
    manifesto = {"files": {}}
    if manifesto_path.exists():
        manifesto = json.loads(manifesto_path.read_text(encoding="utf-8"))
    falta = [(q, t) for q, t in itens if not (pasta / f"{fnv(t)}.mp3").exists()]
    total = sum(len(t) for _, t in itens)
    novos = sum(len(t) for _, t in falta)
    def mil(n):
        return f"{n:,}".replace(",", ".")
    print(f"{len(itens)} trechos {'(narrador e diário)' if diario else 'do narrador'}, {mil(total)} caracteres no total;"
          f" faltam {len(falta)} trechos, {mil(novos)} caracteres.")
    if not falta and not estimar:
        _salvar(manifesto, manifesto_path, pasta, itens)
        print(f"Nada a gerar: os {len(itens)} trechos já estão em {pasta}")
        return 0
    if estimar:
        print("Cada caractere gasta 1 crédito no modelo multilingual v2. Confira o saldo do seu plano antes de gerar.")
        return 0
    chave = os.environ.get("ELEVENLABS_API_KEY")
    voz = os.environ.get("ELEVENLABS_VOICE_ID")
    voz_d = os.environ.get("ELEVENLABS_VOICE_ID_DANIEL") or voz
    if not chave or not voz:
        print("Defina ELEVENLABS_API_KEY e ELEVENLABS_VOICE_ID antes de gerar (veja o começo deste arquivo).")
        return 2
    pasta.mkdir(parents=True, exist_ok=True)
    gastos = 0
    for i, (quem, texto) in enumerate(falta, 1):
        if limite is not None and gastos + len(texto) > limite:
            print(f"Parei no limite de {limite} caracteres. Rode de novo para continuar de onde parou.")
            break
        h = fnv(texto)
        for tentativa in range(4):
            try:
                mp3 = _tts(texto, voz_d if quem == "d" else voz, chave)
                break
            except urllib.error.HTTPError as e:
                msg = e.read().decode("utf-8", "replace")[:300]
                if e.code == 429 and tentativa < 3:
                    time.sleep(5 * (tentativa + 1))
                    continue
                print(f"Erro {e.code} da ElevenLabs: {msg}")
                _salvar(manifesto, manifesto_path, pasta, itens)
                return 1
            except urllib.error.URLError as e:
                if tentativa < 3:
                    time.sleep(3)
                    continue
                print(f"Sem conexão com a ElevenLabs: {e.reason}")
                _salvar(manifesto, manifesto_path, pasta, itens)
                return 1
        (pasta / f"{h}.mp3").write_bytes(mp3)
        gastos += len(texto)
        print(f"  [{i}/{len(falta)}] {'diário' if quem == 'd' else 'narrador'}: {texto[:60]}...")
        if i % 10 == 0:
            _salvar(manifesto, manifesto_path, pasta, itens)
    _salvar(manifesto, manifesto_path, pasta, itens)
    print(f"Pronto: {len(manifesto['files'])} áudios em {pasta}")
    return 0


def _salvar(manifesto: dict, path: Path, pasta: Path, itens: list[tuple[str, str]]) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    quero = {fnv(t) for _, t in itens}
    manifesto["files"] = {p.stem: f"audio/{p.name}" for p in sorted(pasta.glob("*.mp3")) if p.stem in quero}
    path.write_text(json.dumps(manifesto, ensure_ascii=False, indent=1), encoding="utf-8")
    from .export import pagina
    if (pasta.parent / "dados.json").exists():
        pagina(pasta.parent)  # embute a lista nova de áudios na página


if __name__ == "__main__":
    sys.exit(narrar(Path(sys.argv[1]), estimar="--estimar" in sys.argv, diario="--com-diario" in sys.argv))
