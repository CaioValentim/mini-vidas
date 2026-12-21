"""Gera a página da animação (HTML único, com os dados embutidos) a partir de uma simulação."""
from __future__ import annotations

import json
from pathlib import Path

from .sim import simulate

TEMPLATE = Path(__file__).resolve().parent.parent / "web" / "aldeia.html"
# traduções para o inglês (texto em português -> texto em inglês), reaproveitadas entre runs
TRADUCOES = Path(__file__).resolve().parent / "traducoes_en.json"


def _fnv(text: str) -> str:
    # mesmo hash do player (FNV-1a sobre as unidades UTF-16)
    h = 0x811C9DC5
    b = text.encode("utf-16-le")
    for i in range(0, len(b), 2):
        h ^= b[i] | (b[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def textos(data: dict) -> list[str]:
    """Os textos da história que aparecem na tela e são narrados."""
    out = []
    for t in data["techs"]:
        out += [t["nome"], t["texto"], t["vida"]]
    out += [v["desc"] for v in data["villages"]] + [w["name"] for w in data["wars"]]
    for e in data["events"]:
        out += [e["t"], e["x"]]
    out += [d["x"] for d in data["diary"]]
    return [t for t in dict.fromkeys(out) if t]


def ingles(data: dict, run_dir: Path | None = None) -> dict:
    """{fnv(texto pt): texto en} para os textos desta run que já têm tradução."""
    tr = json.loads(TRADUCOES.read_text(encoding="utf-8")) if TRADUCOES.exists() else {}
    if run_dir and (run_dir / "traducoes_en.json").exists():
        tr.update(json.loads((run_dir / "traducoes_en.json").read_text(encoding="utf-8")))
    return {_fnv(t): tr[t] for t in textos(data) if t in tr}


def render_html(data: dict, audios: dict | None = None, en: dict | None = None) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    html = html.replace("/*__DADOS__*/", payload, 1)
    # lista dos áudios gravados (audio/manifest.json) dentro da página, para tocar mesmo sem servidor
    html = html.replace("/*__AUDIOS__*/", json.dumps(audios) if audios else "null", 1)
    en_json = json.dumps(en or {}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return html.replace("/*__EN__*/", en_json, 1)


def pagina(run_dir: Path) -> Path:
    """Refaz aldeia.html a partir de dados.json e dos áudios da run, sem simular de novo."""
    data = json.loads((run_dir / "dados.json").read_text(encoding="utf-8"))
    man = run_dir / "audio" / "manifest.json"
    audios = json.loads(man.read_text(encoding="utf-8")) if man.exists() else None
    page = run_dir / "aldeia.html"
    en = ingles(data, run_dir)
    falta = len(textos(data)) - len(en)
    if falta:
        print(f"Aviso: {falta} textos sem tradução para o inglês (aparecem em português no modo English).")
    page.write_text(render_html(data, audios, en), encoding="utf-8")
    return page


def build(seed: int, out_dir: Path, progress=None) -> Path:
    data = simulate(seed, progress)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "dados.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return pagina(out_dir)
