"""Gera a página da animação (HTML único, com os dados embutidos) a partir de uma simulação."""
from __future__ import annotations

import json
from pathlib import Path

from .sim import simulate

TEMPLATE = Path(__file__).resolve().parent.parent / "web" / "aldeia.html"


def render_html(data: dict, audios: dict | None = None) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    html = html.replace("/*__DADOS__*/", payload, 1)
    # lista dos áudios gravados (audio/manifest.json) dentro da página, para tocar mesmo sem servidor
    return html.replace("/*__AUDIOS__*/", json.dumps(audios) if audios else "null", 1)


def pagina(run_dir: Path) -> Path:
    """Refaz aldeia.html a partir de dados.json e dos áudios da run, sem simular de novo."""
    data = json.loads((run_dir / "dados.json").read_text(encoding="utf-8"))
    man = run_dir / "audio" / "manifest.json"
    audios = json.loads(man.read_text(encoding="utf-8")) if man.exists() else None
    page = run_dir / "aldeia.html"
    page.write_text(render_html(data, audios), encoding="utf-8")
    return page


def build(seed: int, out_dir: Path, progress=None) -> Path:
    data = simulate(seed, progress)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "dados.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return pagina(out_dir)
