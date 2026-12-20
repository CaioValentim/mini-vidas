from mini_vidas.medieval.dados import M, MONTHS
from mini_vidas.medieval.export import render_html
from mini_vidas.medieval.sim import Sim


def _run(seed=7):
    return Sim(seed).run().export()


def test_simulacao_50_anos_com_mil_pessoas():
    d = _run()
    vc = d["stats"]["vc"]
    assert len(vc["pop"]) == MONTHS == 600
    assert 950 <= vc["pop"][0] <= 1050  # começa com ~1000 pessoas
    assert vc["pop"][-1] > vc["pop"][0]  # Ashford cresce com o viajante
    assert len(d["people"]) > 3000


def test_viajante_muda_a_aldeia_e_as_vizinhas_ficam_para_tras():
    d = _run()
    st = d["stats"]
    for k in ("pn", "rb", "ma"):
        assert st["vc"]["lit"][-1] > st[k]["lit"][-1]
        assert st["vc"]["e0"][-1] > st[k]["e0"][-1]
    # a peste mata muito menos em Ashford
    peste = {v: 0 for v in range(4)}
    for p in d["people"]:
        if p[6] == "peste":
            plot = p[10][-1] if p[10] else -1
            peste[d["plots"][plot][2] if plot >= 0 else 0] += 1
    assert peste[0] < min(peste[1], peste[2], peste[3]) * 1.2 or peste[0] / st["vc"]["pop"][M(1348, 3)] < 0.12


def test_viajante_vive_e_morre_no_passado():
    d = _run()
    daniel = next(p for p in d["people"] if p[13] == "viajante")
    assert daniel[4] < 0 and daniel[5] == M(1371, 10)
    assert any(e["k"] == "morte_viajante" for e in d["events"])
    assert len(d["diary"]) > 25


def test_mesma_semente_mesmo_resultado():
    a, b = _run(3), _run(3)
    assert a["stats"]["vc"]["pop"] == b["stats"]["vc"]["pop"]


def test_pagina_embute_os_dados():
    html = render_html({"x": "</script>"})
    assert '<\\/script>' in html and "/*__DADOS__*/" not in html


def test_aldeias_comecam_iguais_e_tem_relatorios_por_decada():
    d = _run(7)
    for v in d["villages"]:
        assert 980 <= d["stats"][v["key"]]["pop"][0] <= 1030
        assert v["senhor"]
    rel = [e for e in d["events"] if e["k"] == "relatorio"]
    assert len(rel) == 20  # 4 aldeias x 5 décadas
    assert len([e for e in d["events"] if e["k"] == "balanco"]) == 5
    assert not [e for e in d["events"] if e["k"] == "cronica"]  # sem crônica ano a ano
    assert len([e for e in d["events"] if e["k"] == "opiniao"]) >= 12


def test_hash_da_narracao_igual_ao_do_player():
    from mini_vidas.medieval.narrar import fnv
    assert fnv("Inês 😀") == "5780888a"  # valor calculado pelo fnv() do aldeia.html
