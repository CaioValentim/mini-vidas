"""Motor da simulação medieval: 1 tick = 1 mês, 600 meses (1326-1375).

Cada pessoa nasce, cresce, trabalha, casa, migra e morre por regras. O viajante entra como
pessoa de Ashford e as tecnologias dele mudam as regras daquela aldeia (colheita, mortalidade,
ofícios, comércio, defesa). As vizinhas só recebem as novidades por difusão.
"""
from __future__ import annotations

import bisect
import math
import random
from collections import Counter, defaultdict

from .dados import (CONTACT, DIARIO, M, MONTHS, NOMES_F, NOMES_M, PERSONAGENS, SOBRENOMES, START_YEAR, TITULOS,
                    TECH_BY_KEY, TECHS, VILLAGES, data_txt)
from .layout import build_map, encode_tiles, nearest_plot

VC, PN, RB, MA = 0, 1, 2, 3
BANDS = [(0, 1), (1, 5)] + [(a, a + 5) for a in range(5, 80, 5)] + [(80, 120)]


def _n(x, d=1):
    """Número com vírgula decimal."""
    return f"{x:.{d}f}".replace(".", ",")


def _pl(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def _e(nomes):
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def _cap(t):
    return t[:1].upper() + t[1:]


def _band(age):
    if age < 1:
        return 0
    if age < 5:
        return 1
    return min(len(BANDS) - 1, 2 + int((age - 5) // 5))
CHILD_AGE = 13
MALE_ONLY = {"soldado", "monge", "padre", "nobre", "ferreiro", "pedreiro"}
BASE_JOBS = {
    "aldeia": {"lavrador": 74, "pastor": 7, "carpinteiro": 3, "ferreiro": 1.5, "tecelao": 5, "oleiro": 2,
               "moleiro": 1, "mercador": 1.2, "curandeiro": 0.5},
    "castelo": {"lavrador": 70, "pastor": 8, "soldado": 9, "ferreiro": 2, "carpinteiro": 2, "tecelao": 4,
                "oleiro": 2, "moleiro": 1, "mercador": 0.6},
    "porto": {"pescador": 30, "lavrador": 44, "mercador": 6, "carpinteiro": 5, "tecelao": 5, "oleiro": 2,
              "pastor": 4, "moleiro": 1},
    "mosteiro": {"monge": 8, "lavrador": 66, "pastor": 11, "tecelao": 5, "carpinteiro": 2, "oleiro": 2,
                 "ferreiro": 1, "moleiro": 1},
}
FARM_JOBS = {"lavrador", "pastor"}
CRAFT_JOBS = {"carpinteiro", "ferreiro", "tecelao", "oleiro", "moleiro", "saboeiro", "vidreiro", "impressor",
              "pedreiro", "engenheiro"}
# Ofícios que o viajante cria e onde trabalham
TECH_JOBS = {"saboeiro": "sabao", "vidreiro": "oculos", "impressor": "imprensa", "mestre": "escola",
             "enfermeiro": "hospital", "medico": "universidade", "engenheiro": "universidade", "pedreiro": "tijolos"}

PLAGUE_START = {RB: M(1348, 4), VC: M(1348, 5), PN: M(1348, 6), MA: M(1348, 7)}
PLAGUE_LEN = 15
POX = (M(1337, 5), M(1338, 8))
WEATHER_FIXED = {1330: 0.72, 1346: 0.52, 1347: 0.8, 1351: 0.82, 1369: 0.62}


class Person:
    __slots__ = ("id", "v", "first", "last", "sex", "b", "d", "cause", "fa", "mo", "sp", "plot", "res", "jobs",
                 "lit", "vac", "tag", "last_birth", "protect", "kids")

    def __init__(self, pid, v, first, last, sex, b):
        self.id, self.v, self.first, self.last, self.sex, self.b = pid, v, first, last, sex, b
        self.d = None
        self.cause = None
        self.fa = self.mo = self.sp = None
        self.plot = -1
        self.res = []
        self.jobs = []
        self.lit = None
        self.vac = False
        self.tag = None
        self.last_birth = -99
        self.protect = -1
        self.kids = 0

    def age(self, m):
        return (m - self.b) / 12

    @property
    def job(self):
        return self.jobs[-1][1] if self.jobs else None

    @property
    def name(self):
        return f"{self.first} {self.last}".strip()


class Village:
    def __init__(self, idx, spec, plots):
        self.idx, self.spec = idx, spec
        self.key, self.name, self.kind = spec["key"], spec["name"], spec["kind"]
        self.plots = plots  # ids globais
        self.techs: dict[str, int] = {}
        self.food = 0.0
        self.wealth = 0.0
        self.hunger = 0.0
        self.deaths = 0
        self.births = 0
        self.death_ages = []  # (m, idade)
        self.infant = []  # meses das mortes antes de 1 ano
        self.death_ms = []
        self.exposure = []
        self.birth_ms = []
        self.lord = spec["lord"]
        self.contact = CONTACT.get(spec["key"], 1.0)
        self.free_plots = set()
        self.war_deaths = 0
        self.emigrated = 0
        self.immigrated = 0
        self.revolt = None
        self.log = defaultdict(list)  # impactos: chave -> [(mês, valor)]

    def since(self, key, m0):
        return sum(v for mm, v in self.log[key] if mm > m0)

    def has(self, k):
        return k in self.techs

    def mult(self, key, m):
        r = 1.0
        for k, mm in self.techs.items():
            if mm <= m:
                r *= TECH_BY_KEY[k]["ef"].get(key, 1.0)
        # sem o viajante por perto, as vizinhas aplicam as ideias pela metade
        return r if self.idx == 0 else r ** 0.6


class Sim:
    def __init__(self, seed: int = 7):
        self.seed = seed
        self.rnd = random.Random(seed)
        self.map = build_map(seed)
        self.people: list[Person] = []
        self.alive: list[Person] = []
        self.events = []
        self.diary = []
        self.buildings = []
        self.walls = []
        self.wars = []
        self.fires = []
        self.caravans = []  # [m, de, para, n]
        self.migrations = []  # [m, de, para, familias]
        self.stats = {v["key"]: defaultdict(list) for v in VILLAGES}
        self.traveler_stats = []
        self.tags = {}
        self.weather = {}
        self.saved_lives = 0.0
        # lotes globais
        self.plots = []  # [x, y, v, intervals, up, special]
        self.villages = []
        for vi, (spec, vs) in enumerate(zip(VILLAGES, self.map["villages"])):
            ids = []
            for x, y in vs["plots"]:
                ids.append(len(self.plots))
                self.plots.append({"x": x, "y": y, "v": vi, "iv": [], "up": None, "sp": None, "open": None})
            self.villages.append(Village(vi, spec, ids))
        for vi, v in enumerate(self.villages):
            v.site = self.map["villages"][vi]
        self.occ = Counter()
        self._setup_buildings()
        self._populate()
        self.traveler = None

    # ------------------------------------------------------------------ montagem
    def _reserve(self, vi, dx, dy, kind, a=0, z=None):
        v = self.villages[vi]
        cx, cy = v.site["center"]
        taken = {i for i, pid in enumerate(v.plots) if self.plots[pid]["sp"] or self.occ[pid]}
        local = [[self.plots[p]["x"], self.plots[p]["y"]] for p in v.plots]
        i = nearest_plot(local, taken, cx + dx, cy + dy)
        pid = v.plots[i]
        self.plots[pid]["sp"] = kind
        p = self.plots[pid]
        self.buildings.append({"t": kind, "v": vi, "x": p["x"], "y": p["y"], "w": 4, "h": 4, "a": a, "z": z,
                               "plot": pid})
        return pid

    def _building(self, vi, kind, x, y, w, h, a=0, z=None):
        self.buildings.append({"t": kind, "v": vi, "x": x, "y": y, "w": w, "h": h, "a": a, "z": z, "plot": -1})

    def _setup_buildings(self):
        for vi, v in enumerate(self.villages):
            cx, cy = v.site["center"]
            if v.kind == "aldeia":
                self._building(vi, "igreja", cx - 4, cy - 12, 8, 8)
                self._building(vi, "poco", cx - 1, cy - 1, 3, 3, 0, TECH_BY_KEY["bomba"]["m"])
                self._building(vi, "chafariz", cx - 2, cy - 2, 5, 5, TECH_BY_KEY["bomba"]["m"])
                self._building(vi, "mercado", cx + 5, cy - 2, 7, 5)
                self._building(vi, "paco", cx - 4, cy + 5, 9, 6, TECH_BY_KEY["foral"]["m"])
                for k in range(3):
                    self._reserve(vi, -8 + 8 * k, -19, "cemiterio")
                self.traveler_plot = self._reserve(vi, 18, -8, "casa_viajante", M(1326, 10))
                self._reserve(vi, 19, 1, "oficina", M(1327, 6))
                self._reserve(vi, -18, 6, "forja")
                self._reserve(vi, 30, -28, "moinho_vento_site")
                self._reserve(vi, -22, -20, "solar")
            elif v.kind == "castelo":
                self._building(vi, "castelo", cx - 13, cy - 13, 18, 18)
                self._reserve(vi, 10, 2, "igreja_peq")
                self._reserve(vi, 2, 12, "poco_plot")
                self._reserve(vi, 14, -12, "cemiterio")
                self._reserve(vi, 18, -10, "cemiterio")
                self._reserve(vi, -10, 12, "forja")
            elif v.kind == "mosteiro":
                self._building(vi, "mosteiro", cx - 13, cy - 13, 18, 18)
                self._reserve(vi, 10, 0, "poco_plot")
                self._reserve(vi, 4, -16, "cemiterio")
                self._reserve(vi, 10, -14, "cemiterio")
            else:
                self._building(vi, "capela", cx - 4, cy - 4, 5, 5)
                self._building(vi, "poco", cx + 2, cy + 1, 3, 3)
                self._reserve(vi, 10, -6, "cemiterio")
                self._reserve(vi, 14, -6, "cemiterio")
                self._reserve(vi, -10, 8, "mercado_plot")
                self._reserve(vi, 8, -12, "solar")
            r = v.site["river"]
            if r and vi in (VC, RB):
                x, y, side = r
                self._building(vi, "moinho_agua", x, y, 4, 4)
                if vi == RB:
                    self._building(vi, "cais", x + (0 if side > 0 else 1), y + 6, 4, 3)
        # remove o lugar provisório do moinho de vento (só servia para afastar casas)
        self.buildings = [b for b in self.buildings if b["t"] != "moinho_vento_site"]
        for p in self.plots:
            if p["sp"] == "moinho_vento_site":
                p["sp"] = "reservado"

    def _new_person(self, v, sex, b, first=None, last=None):
        rnd = self.rnd
        first = first or rnd.choice(NOMES_M if sex == "M" else NOMES_F)
        last = last if last is not None else rnd.choice(SOBRENOMES)
        p = Person(len(self.people), v, first, last, sex, b)
        self.people.append(p)
        return p

    def _set_plot(self, p, pid, m):
        if p.plot == pid:
            return
        p.plot = pid
        p.res.append([m, pid])
        if pid >= 0:
            p.v = self.plots[pid]["v"]

    def _set_job(self, p, job, m):
        if p.job != job:
            p.jobs.append([m, job])

    def _free_plot(self, vi, near_center=True, m=0):
        v = self.villages[vi]
        for pid in v.plots:
            pl = self.plots[pid]
            if pl["sp"] is None and self.occ[pid] == 0:
                return pid
        return -1

    def _populate(self):
        rnd = self.rnd
        for vi, spec in enumerate(VILLAGES):
            target = spec["pop"]
            n = 0
            v = self.villages[vi]
            while n < target:
                pid = self._free_plot(vi)
                last = rnd.choice(SOBRENOMES)
                ha = rnd.randint(20, 52)
                wa = max(16, ha - rnd.randint(0, 9))
                h = self._new_person(vi, "M", -ha * 12 - rnd.randint(0, 11), last=last)
                w = self._new_person(vi, "F", -wa * 12 - rnd.randint(0, 11), last=rnd.choice(SOBRENOMES))
                h.sp, w.sp = w.id, h.id
                members = [h, w]
                kids = max(0, min(int((wa - 17) / 2.6), rnd.randint(0, 6)))
                for k in range(kids):
                    age = rnd.uniform(0, max(0.5, wa - 17))
                    if age > 15 and rnd.random() < 0.5:
                        continue
                    c = self._new_person(vi, rnd.choice("MF"), -int(age * 12) - rnd.randint(0, 11), last=last)
                    c.fa, c.mo = h.id, w.id
                    members.append(c)
                if rnd.random() < 0.22:
                    g = self._new_person(vi, rnd.choice("MF"), -rnd.randint(55, 74) * 12, last=last)
                    members.append(g)
                for p in members:
                    self._set_plot(p, pid, 0)
                    self.occ[pid] += 1
                    if p.age(0) >= CHILD_AGE:
                        self._set_job(p, self._pick_job(v, p, 0), 0)
                    p.vac = p.age(0) > 12 and rnd.random() < 0.6  # adultos que já tiveram varíola
                    if p.job in ("monge", "padre", "nobre") or (p.job == "mercador" and rnd.random() < 0.5):
                        p.lit = 0
                n += len(members)
        self.alive = list(self.people)
        # personagens da história
        for key, vk, name, sex, age, job in PERSONAGENS:
            vi = [x["key"] for x in VILLAGES].index(vk)
            cands = [p for p in self.alive if p.v == vi and p.sex == sex and abs(p.age(0) - age) < 4
                     and p.tag is None and (key not in ("ines", "leonor") or p.sp is None or True)]
            p = rnd.choice(cands)
            first, _, last = name.partition(" ")
            if name.startswith(TITULOS):
                p.first, p.last = name, ""
            else:
                p.first, p.last = first, last
            p.tag = key
            self._set_job(p, job, 0)
            if key in ("anselmo", "rodrigo", "goncalo", "vasco", "bento", "walter", "matilda"):
                p.lit = 0 if key != "bento" else None
            if key in ("ines", "matilda"):  # viúvas
                self._kill(p.sp, 0, "febre", silent=True) if p.sp is not None else None
                p.sp = None
            if key == "leonor":
                p.sp = None
            p.protect = 10**9
            self.tags[key] = p
        for p in self.people:  # filhos não casados não podem ter cônjuge herdado
            if p.sp is not None and self.people[p.sp].d is not None:
                p.sp = None

    def _pick_job(self, v: Village, p: Person, m: int) -> str:
        rnd = self.rnd
        w = dict(BASE_JOBS[v.kind])
        if v.idx == VC or v.techs:
            for job, tk in TECH_JOBS.items():
                if v.has(tk) and v.techs[tk] <= m:
                    w[job] = w.get(job, 0) + 3
        if v.has("roca"):
            w["tecelao"] = w.get("tecelao", 0) + 4
        if v.has("contabilidade"):
            w["mercador"] = w.get("mercador", 0) + 2
        far = self._farm_share(v, m)
        tot_farm = sum(w[j] for j in w if j in FARM_JOBS)
        other = sum(w[j] for j in w if j not in FARM_JOBS)
        if other > 0 and tot_farm > 0:
            for j in w:
                if j in FARM_JOBS:
                    w[j] *= far / (tot_farm / (tot_farm + other))
        jobs = [j for j in w if not (p.sex == "F" and j in MALE_ONLY)]
        return rnd.choices(jobs, [w[j] for j in jobs])[0]

    def _farm_share(self, v: Village, m: int) -> float:
        base = 0.81 if v.kind != "porto" else 0.48
        return max(0.28, min(base, base / (v.mult("farm", m) ** 0.85)))

    def _kill(self, pid_or_p, m, cause, silent=False):
        p = pid_or_p if isinstance(pid_or_p, Person) else self.people[pid_or_p]
        if p.d is not None:
            return
        p.d = m
        p.cause = cause
        v = self.villages[p.v]
        v.deaths += 1
        v.death_ages.append((m, p.age(m)))
        v.death_ms.append(m)
        if p.age(m) < 1:
            v.infant.append(m)
        if p.plot >= 0:
            self.occ[p.plot] -= 1
        if p.sp is not None:
            s = self.people[p.sp]
            if s.sp == p.id:
                s.sp = None

    @staticmethod
    def _life_exp(v, m):
        lo = bisect.bisect_right(v.death_ms, m - 120)
        dth = [0] * len(BANDS)
        for _, a in v.death_ages[lo:]:
            dth[_band(a)] += 1
        win = v.exposure[-120:]
        if len(win) < 24:
            return None
        py = [sum(e[i] for e in win) / 12 for i in range(len(BANDS))]
        alive, e0 = 1.0, 0.0
        for i, (a0, a1) in enumerate(BANDS):
            n = a1 - a0
            rate = dth[i] / py[i] if py[i] > 0 else 0.5
            if i == len(BANDS) - 1:
                e0 += alive / max(rate, 0.05)
                break
            q = min(1.0, n * rate / (1 + n * rate / 2))
            dead = alive * q
            e0 += n * (alive - dead / 2)
            alive -= dead
        return e0

    # ------------------------------------------------------------------ texto
    def event(self, m, v, kind, title, text, nar=1, who="n", cv=None, cz=None):
        """cv/cz: aldeia e zoom para onde a câmera vai quando o evento é narrado (padrão: a própria aldeia)."""
        e = {"m": m, "v": v, "k": kind, "t": title, "x": text, "nar": nar, "who": who}
        if cv is not None:
            e["cv"] = cv
        if cz is not None:
            e["cz"] = cz
        self.events.append(e)

    def say(self, m, text):
        self.diary.append({"m": m, "x": text})

    # ------------------------------------------------------------------ simulação
    def run(self, progress=None):
        rnd = self.rnd
        for y in range(START_YEAR, START_YEAR + 51):
            self.weather[y] = WEATHER_FIXED.get(y, max(0.62, min(1.28, rnd.gauss(1.0, 0.13))))
        for v in self.villages:
            cons = self._consumption(v, 0)
            v.food = cons * 6
            v.wealth = len(v.plots) * 2.0
        diary = sorted(DIARIO, key=lambda e: e[0])
        di = 0
        for m in range(MONTHS):
            while di < len(diary) and diary[di][0] <= m:
                self.say(*diary[di])
                di += 1
            self._script(m)
            self._techs(m)
            self._deaths(m)
            self._births(m)
            if 3 <= m % 12 <= 9:
                self._marriages(m)
            if m % 12 == 0:
                self._jobs(m)
            self._economy(m)
            self._migration(m)
            self._literacy(m)
            self.alive = [p for p in self.alive if p.d is None]
            self._occupancy(m)
            self._record(m)
            for vm, vi in self.VIEWS:
                if vm == m:
                    self._view(m, vi)
            if m % 120 == 119:
                self._decade(m)
            if m % 12 == 11:
                if progress:
                    progress(f"{START_YEAR + m // 12}: " + " | ".join(
                        f"{v.name} {sum(1 for p in self.alive if p.v == v.idx)}" for v in self.villages))
        self._epilogo(MONTHS - 1)
        for pid, pl in enumerate(self.plots):
            if pl["open"] is not None:
                pl["iv"].append([pl["open"], MONTHS])
        return self

    # --- tecnologias
    def _adopt(self, v: Village, key: str, m: int, announce=True):
        if v.has(key):
            return
        v.techs[key] = m
        t = TECH_BY_KEY[key]
        rnd = self.rnd
        if t.get("predio") and t["predio"] not in ("bateria",):
            spots = {"moinho_vento": (30, -28), "lazareto": (44, 30), "maquina_vapor": (-34, 4),
                     "universidade": (-20, 18), "celeiro": (6, 20), "escola": (-18, -8), "hospital": (20, 14),
                     "tipografia": (-8, 18), "olaria": (-28, -10), "saboaria": (-16, -18), "vidraria": (18, -18),
                     "tecelagem": (-26, 2), "forja_alta": (-26, 12), "serraria": (-30, -2)}
            dx, dy = spots.get(t["predio"], (rnd.randint(-20, 20), rnd.randint(-20, 20)))
            if v.idx != VC:
                dx, dy = dx * 0.45, dy * 0.45
            z = M(1350, 6) if t["predio"] == "lazareto" else None
            if v.idx == VC and t["predio"] == "moinho_vento":
                pid = next(i for i in v.plots if self.plots[i]["sp"] == "reservado")
                self.plots[pid]["sp"] = "moinho_vento"
                pl = self.plots[pid]
                self.buildings.append({"t": "moinho_vento", "v": v.idx, "x": pl["x"], "y": pl["y"], "w": 4, "h": 4,
                                       "a": m, "z": None, "plot": pid})
            else:
                self._reserve_build(v.idx, dx, dy, t["predio"], m, z)
        if key == "tijolos":
            for pid in v.plots:
                if self.plots[pid]["up"] is None:
                    self.plots[pid]["up"] = m + rnd.randint(2, 150 if v.idx == VC else 260)
        if key in ("palicada", "muralha"):
            r = self._radius(v) + 3
            self.walls.append({"v": v.idx, "k": key, "a": m, "r": round(r, 1)})
        if key == "vacina":
            for p in self.alive:
                if p.v == v.idx and p.age(m) < 30:
                    p.vac = True
        if announce and v.idx != VC:
            self.event(m, v.idx, "difusao", f"{v.name} adota: {t['nome']}",
                       f"A novidade de Ashford chega a {v.name}: {t['nome'].lower()}.", nar=0)

    def _reserve_build(self, vi, dx, dy, kind, m, z=None):
        v = self.villages[vi]
        cx, cy = v.site["center"]
        local = [[self.plots[p]["x"], self.plots[p]["y"]] for p in v.plots]
        taken = {i for i, pid in enumerate(v.plots) if self.plots[pid]["sp"] or self.occ[pid]}
        i = nearest_plot(local, taken, cx + dx, cy + dy)
        if i < 0:
            return
        pid = v.plots[i]
        self.plots[pid]["sp"] = kind
        p = self.plots[pid]
        self.buildings.append({"t": kind, "v": vi, "x": p["x"], "y": p["y"], "w": 4, "h": 4, "a": m, "z": z,
                               "plot": pid})

    def _techs(self, m):
        vc = self.villages[VC]
        for t in TECHS:
            if t["m"] == m:
                self._adopt(vc, t["key"], m)
                self.event(m, VC, "tecnologia", t["nome"], t["texto"])
        if m % 12 == 6:  # difusão anual
            spread = min(2.6, vc.mult("spread", m))
            for v in self.villages[1:]:
                for k, mm in vc.techs.items():
                    t = TECH_BY_KEY[k]
                    if v.has(k) or m - mm < 18 or m < t.get("segredo", 0):
                        continue
                    if k == "foral":
                        continue
                    p = 0.045 * t.get("dif", 0.5) * v.contact * spread
                    if k in ("escola", "imprensa", "universidade", "livro") and v.kind == "mosteiro":
                        p *= 2.5
                    if k in ("quarentena", "polvora"):
                        p = max(p, 0.35 * v.contact)
                    if self.rnd.random() < p:
                        self._adopt(v, k, m)

    def _radius(self, v):
        cx, cy = v.site["center"]
        ds = [math.hypot(self.plots[p]["x"] + 2 - cx, self.plots[p]["y"] + 2 - cy) for p in v.plots
              if self.occ[p] > 0]
        ds.sort()
        return ds[int(len(ds) * 0.93)] if ds else 10

    # --- vida e morte
    def _consumption(self, v, m):
        c = 0.0
        for p in self.alive:
            if p.v == v.idx:
                c += 0.6 if p.age(m) < 12 else 1.0
        return c

    @staticmethod
    def _q(age):
        if age < 1:
            return 0.21
        if age < 5:
            return 0.045
        if age < 15:
            return 0.011
        if age < 40:
            return 0.012
        if age < 50:
            return 0.018
        if age < 60:
            return 0.033
        if age < 70:
            return 0.065
        if age < 80:
            return 0.13
        return 0.25

    def _deaths(self, m):
        rnd = self.rnd
        mults = {}
        for v in self.villages:
            mults[v.idx] = (v.mult("child", m), v.mult("health", m), v.hunger * v.mult("store", m), v.mult("plague", m))
        for p in self.alive:
            if p.d is not None or p.protect > m:
                continue
            age = p.age(m)
            child, health, hunger, plague = mults[p.v]
            q = self._q(age)
            mul = (child * (health ** 0.3)) if age < 5 else health
            if age >= 60:
                mul = mul ** 0.5
            mul *= 1 + 3.2 * hunger * (1.4 if age < 5 or age > 60 else 1)
            pm = (1 - (1 - min(q, 0.95)) ** (1 / 12)) * mul
            cause = None
            if rnd.random() < pm:
                if hunger > 0.1 and rnd.random() < hunger * 0.7:
                    cause = "fome"
                elif age < 1:
                    cause = rnd.choice(["doença de recém-nascido", "febre", "disenteria"])
                elif age < 5:
                    cause = rnd.choice(["disenteria", "febre", "sarampo", "tosse"])
                elif age >= 62:
                    cause = rnd.choice(["velhice", "velhice", "pneumonia", "febre"])
                else:
                    cause = rnd.choices(["febre", "disenteria", "pneumonia", "acidente", "violência", "infecção"],
                                        [4, 2, 2, 1.4, 0.7, 2])[0]
            # varíola
            if cause is None and POX[0] <= m <= POX[1] and age < 15 and not p.vac:
                if rnd.random() < 0.016:
                    cause = "varíola"
                elif rnd.random() < 0.05:
                    p.vac = True  # pegou e sobreviveu
            # peste negra
            ps = PLAGUE_START[p.v]
            if cause is None and ps <= m < ps + PLAGUE_LEN:
                k = (m - ps + 0.5) / PLAGUE_LEN
                w = math.sin(math.pi * k) * math.pi / 2 / PLAGUE_LEN
                total = 0.5 * plague * (1.1 if age > 55 or age < 5 else 1.0)
                if rnd.random() < total * w:
                    cause = "peste"
            if cause:
                self._kill(p, m, cause)

    def _births(self, m):
        rnd = self.rnd
        fert = {}
        for v in self.villages:
            fert[v.idx] = (max(0.15, 1 - 1.6 * v.hunger), v.mult("birth", m))
        for w in list(self.alive):
            if w.sex != "F" or w.d is not None or w.sp is None or w.tag in ("ines",):
                continue
            age = w.age(m)
            if not 16 <= age <= 44 or m - w.last_birth < 16:
                continue
            h = self.people[w.sp]
            if h.d is not None or h.v != w.v or h.tag == "viajante":
                continue
            f, bm = fert[w.v]
            base = 0.39 if age < 35 else 0.23
            if rnd.random() < base / 12 * f:
                self._child(w, h, m)
                if w.protect <= m and rnd.random() < 0.016 * bm:
                    self._kill(w, m, "parto")

    def _child(self, mother, father, m, first=None, sex=None, tag=None):
        v = self.villages[mother.v]
        sex = sex or self.rnd.choice("MF")
        grand = next((x for x in (mother, father) if x.tag in ("clara", "tome")), None)
        if grand and not getattr(self, "first_grandchild", False):
            self.first_grandchild = True
            first = "Arthur" if sex == "M" else "Agnes"
            self.say(m, f"Nasceu meu primeiro neto, {'filho' if sex == 'M' else 'filha'} de {grand.first}. "
                        f"Deram-lhe o nome de {first}, {'como o irmão que perdemos' if sex == 'M' else 'como a avó'}. "
                        "Segurei no colo uma pessoa que nunca vai saber o que é um celular, e chorei de alegria.")
        c = self._new_person(mother.v, sex, m, first=first, last=father.last if not father.first.startswith(TITULOS) else mother.last)
        c.fa, c.mo = father.id, mother.id
        c.tag = tag
        mother.last_birth = m
        mother.kids += 1
        father.kids += 1
        self._set_plot(c, mother.plot, m)
        self.occ[mother.plot] += 1
        v.births += 1
        v.birth_ms.append(m)
        if v.has("vacina"):
            c.vac = True
        self.alive.append(c)
        return c

    def _marriages(self, m):
        rnd = self.rnd
        singles_m = defaultdict(list)
        singles_f = defaultdict(list)
        for p in self.alive:
            if p.sp is not None or p.d is not None or p.tag in ("viajante", "ines", "anselmo", "goncalo"):
                continue
            if p.job in ("monge", "padre"):
                continue
            a = p.age(m)
            if p.sex == "M" and 19 <= a <= 50:
                singles_m[p.v].append(p)
            elif p.sex == "F" and 16 <= a <= 40:
                singles_f[p.v].append(p)
        for vi, men in singles_m.items():
            rnd.shuffle(men)
            for h in men:
                if rnd.random() > 0.045:
                    continue
                pool_v = vi
                if rnd.random() < 0.07:
                    pool_v = rnd.randrange(4)
                pool = singles_f[pool_v]
                if not pool:
                    continue
                for _ in range(4):
                    w = rnd.choice(pool)
                    if w.sp is None and not (w.fa is not None and w.fa == h.fa) and abs(w.age(m) - h.age(m) + 3) < 14:
                        break
                else:
                    continue
                pool.remove(w)
                h.sp, w.sp = w.id, h.id
                pid = h.plot
                if rnd.random() < 0.62 or self.occ[h.plot] > 6:
                    np_ = self._free_plot(h.v)
                    if np_ >= 0:
                        pid = np_
                for p in (h, w):
                    if p.plot != pid:
                        if p.plot >= 0:
                            self.occ[p.plot] -= 1
                        self._set_plot(p, pid, m)
                        self.occ[pid] += 1
                if w.v != vi:
                    pass

    def _jobs(self, m):
        rnd = self.rnd
        for v in self.villages:
            people = [p for p in self.alive if p.v == v.idx and p.age(m) >= CHILD_AGE]
            for p in people:
                if p.job is None or p.job == "crianca":
                    self._set_job(p, self._pick_job(v, p, m), m)
            if not v.techs:
                continue
            # rebalanceamento: menos lavradores conforme a produtividade sobe
            workers = [p for p in people if p.age(m) < 60 and p.tag is None]
            farm = [p for p in workers if p.job in FARM_JOBS]
            target = self._farm_share(v, m) * len(workers)
            excess = len(farm) - target
            if excess > 0:
                rnd.shuffle(farm)
                young_first = sorted(farm, key=lambda p: p.age(m))
                for p in young_first[:int(excess * 0.35)]:
                    self._set_job(p, self._pick_job(v, p, m) if rnd.random() < 0.3 else self._craft_job(v, p, m), m)
            elif excess < -len(workers) * 0.05:
                crafts = [p for p in workers if p.job in CRAFT_JOBS]
                rnd.shuffle(crafts)
                for p in crafts[:int(-excess * 0.5)]:
                    self._set_job(p, "lavrador", m)

    def _craft_job(self, v, p, m):
        opts = ["carpinteiro", "tecelao", "oleiro", "mercador"]
        for job, tk in TECH_JOBS.items():
            if v.has(tk) and v.techs[tk] <= m:
                opts += [job] * 2
        if v.has("roca"):
            opts += ["tecelao"] * 2
        if v.has("aco"):
            opts += ["ferreiro"]
        opts = [j for j in opts if not (p.sex == "F" and j in MALE_ONLY)]
        return self.rnd.choice(opts)

    def _economy(self, m):
        year = START_YEAR + m // 12
        for v in self.villages:
            cons = self._consumption(v, m)
            jobs = Counter(p.job for p in self.alive if p.v == v.idx and CHILD_AGE <= p.age(m) < 66)
            tax = 0.12 + 0.18 * v.lord
            if v.has("foral") and v.techs["foral"] <= m:
                tax = 0.09
            if m % 12 == 8:  # colheita de setembro
                farmers = jobs["lavrador"] + 0.5 * jobs["pastor"]
                harvest = farmers * 30.5 * v.mult("farm", m) * self.weather[year] * (1 - tax)
                v.food += harvest
                v.last_harvest = harvest
            v.food += (jobs["pescador"] * 1.25 + jobs["pastor"] * 0.45) * (1.0 if v.kind == "porto" else 0.8)
            if v.food >= cons:
                v.food -= cons
                v.hunger = max(0.0, v.hunger - 0.25)
            else:
                v.hunger = min(0.85, (1 - v.food / cons) * v.mult("store", m)) if cons else 0
                v.food = 0
            cap = cons * 16
            if v.food > cap:
                v.wealth += (v.food - cap) * 0.25
                v.food = cap
            crafts = sum(jobs[j] for j in CRAFT_JOBS) + jobs["mercador"] * 1.5
            income = crafts * 0.55 * v.mult("craft", m) * v.mult("trade", m) * (1 - tax * 0.5)
            if v.idx != VC:
                vc0 = self.villages[VC]
                rivals = sum(1 for k in ("roca", "aco", "oculos", "imprensa", "sabao", "tijolos", "papel", "relogio")
                             if vc0.has(k) and vc0.techs[k] <= m and not v.has(k))
                if rivals:
                    lost = income * min(0.3, 0.035 * rivals) * (0.6 if v.kind == "castelo" else 1.0)
                    income -= lost
                    v.log["concorrencia"].append((m, lost))
            v.wealth = v.wealth * 0.988 + income
            v.income = income
        # ajuda de grãos de Ashford às vizinhas com fome (depois que há celeiros e contas)
        vc = self.villages[VC]
        if vc.has("contabilidade") and m % 3 == 0:
            for v in self.villages[1:]:
                if v.hunger > 0.15 and vc.food > self._consumption(vc, m) * 8:
                    give = min(vc.food * 0.25, self._consumption(v, m) * 2)
                    vc.food -= give
                    v.food += give
                    v.log["ajuda"].append((m, give))
                    v.contact = min(2.5, v.contact * 1.02)
                    self.caravans.append([m, VC, v.idx, 3])
                    if not getattr(v, "aid_told", False) or m - v.aid_told > 36:
                        v.aid_told = m
                        self.event(m, v.idx, "ajuda", f"Grãos para {v.name}",
                                   f"{v.name} passa fome. Carroças de Ashford levam grão dos celeiros, "
                                   f"vendido fiado ou dado de graça.")
        # caravanas de comércio
        if vc.has("contabilidade"):
            for v in self.villages[1:]:
                val = vc.income * 0.12 * v.contact / 3
                n = int(val / 9 + self.rnd.random())
                if n > 0:
                    n = min(n, 4)
                    self.caravans.append([m, VC, v.idx, n])
                    v.wealth += val * 0.4
                    vc.wealth += val * 0.15
                    v.log["comercio"].append((m, val * 0.4))

    def _quality(self, v, m):
        pop = sum(1 for p in self.alive if p.v == v.idx) or 1
        q = (1 - v.hunger) * 2 + min(3, v.wealth / pop) * 0.6 + (2 - v.mult("health", m) - v.mult("child", m)) * 2
        q -= v.lord * 0.8
        if v.has("foral"):
            q += 1.0
        return q

    def _migration(self, m):
        rnd = self.rnd
        vc = self.villages[VC]
        qv = self._quality(vc, m)
        plague_month = any(PLAGUE_START[i] <= m < PLAGUE_START[i] + PLAGUE_LEN for i in range(4))
        for v in self.villages[1:]:
            diff = qv - self._quality(v, m)
            rate = max(0.0, diff) * 0.00028
            if v.idx == PN and v.revolt != "vitoria":
                rate *= 0.45
            if PLAGUE_START[v.idx] + PLAGUE_LEN <= m < PLAGUE_START[v.idx] + PLAGUE_LEN + 30:
                rate *= 2.2
            if plague_month and vc.has("quarentena"):
                rate *= 0.3
            rate = min(rate, 0.006)
            if rate <= 0:
                continue
            fam = 0
            occupied = [pid for pid in v.plots if self.occ[pid] > 0 and self.plots[pid]["sp"] is None]
            for pid in occupied:
                if rnd.random() < rate:
                    dest = self._free_plot(VC)
                    if dest < 0:
                        break
                    members = [p for p in self.alive if p.plot == pid and p.d is None and p.protect <= m
                               and p.tag is None]
                    if not members:
                        continue
                    for p in members:
                        self.occ[pid] -= 1
                        self._set_plot(p, dest, m)
                        self.occ[dest] += 1
                    fam += 1
                    v.emigrated += len(members)
                    v.log["emigrou"].append((m, len(members)))
                    vc.immigrated += len(members)
                    self._occupancy_plot(pid, m)
                    self._occupancy_plot(dest, m)
            if fam:
                self.migrations.append([m, v.idx, VC, fam])

    def _literacy(self, m):
        rnd = self.rnd
        rates = {}
        for v in self.villages:
            lm = v.mult("lit", m) if (v.has("escola") or v.has("imprensa")) else 0
            rates[v.idx] = lm if v.idx == VC else lm * 0.3
        for p in self.alive:
            if p.lit is not None:
                continue
            lm = rates[p.v]
            if not lm:
                continue
            a = p.age(m)
            if 7 <= a < 14:
                if rnd.random() < 0.012 * lm:
                    p.lit = m
            elif 14 <= a < 50 and rnd.random() < 0.0009 * lm:
                p.lit = m

    def _occupancy_plot(self, pid, m):
        pl = self.plots[pid]
        if self.occ[pid] > 0 and pl["open"] is None:
            pl["open"] = m
        elif self.occ[pid] <= 0 and pl["open"] is not None:
            if m > pl["open"]:
                pl["iv"].append([pl["open"], m])
            pl["open"] = None

    def _occupancy(self, m):
        for pid in range(len(self.plots)):
            self._occupancy_plot(pid, m)

    # --- estatísticas
    def _record(self, m):
        by_v = defaultdict(list)
        for p in self.alive:
            by_v[p.v].append(p)
        for v in self.villages:
            ps = by_v[v.idx]
            pop = len(ps)
            st = self.stats[v.key]
            older = [p for p in ps if p.age(m) >= 10]
            lit = sum(1 for p in older if p.lit is not None and p.lit <= m) / max(1, len(older))
            # tábua de vida do período: mortes e pessoas-ano por faixa etária nos últimos 10 anos
            exp = [0] * len(BANDS)
            for p in ps:
                exp[_band(p.age(m))] += 1
            v.exposure.append(exp)
            if m % 12 == 11 or not hasattr(v, "e0"):
                v.e0 = self._life_exp(v, m)
            e0 = v.e0
            births_w = bisect.bisect_right(v.birth_ms, m - 12) - bisect.bisect_right(v.birth_ms, m - 132)
            inf_w = len(v.infant) - bisect.bisect_right(v.infant, m - 132)
            men = sum(1 for p in ps if p.sex == "M" and 16 <= p.age(m) <= 50)
            army = men * 0.55 * v.mult("defense", m) * (1.8 if v.kind == "castelo" and v.revolt != "vitoria" else 1)
            cons = sum(0.6 if p.age(m) < 12 else 1 for p in ps) or 1
            st["pop"].append(pop)
            st["e0"].append(round(e0, 1) if e0 else None)
            st["lit"].append(round(lit * 100, 1))
            st["food"].append(round(v.food / cons, 1))
            st["hunger"].append(round(v.hunger * 100))
            st["wealth"].append(round(v.wealth / max(1, pop), 2))
            st["army"].append(round(army))
            st["inf"].append(round(1000 * inf_w / births_w) if births_w > 80 else None)
            st["deaths"].append(v.deaths)
            st["births"].append(v.births)
            st["techs"].append(len([k for k, mm in v.techs.items() if mm <= m]))
            st["farm"].append(round(v.mult("farm", m), 2))
        if m % 12 == 11:
            vc_pop = len(by_v[VC])
            others = [self.villages[i] for i in (1, 2, 3)]
            # vidas salvas: mortes que Ashford teria tido com a taxa média das vizinhas neste ano
            def rate(v):
                d = self.stats[v.key]["deaths"]
                pops = self.stats[v.key]["pop"][-12:]
                return (d[-1] - (d[-13] if len(d) > 12 else 0)) / max(1, sum(pops) / 12)
            nb = sum(rate(v) for v in others) / 3
            self.saved_lives += max(0.0, (nb - rate(self.villages[VC])) * vc_pop)
            d = self.tags.get("viajante")
            age = d.age(m) if d and d.d is None else None
            self.traveler_stats.append({"y": START_YEAR + m // 12, "age": round(age) if age else None,
                                        "saved": round(self.saved_lives),
                                        "techs": len(self.villages[VC].techs)})

    # ------------------------------------------------------------------ relatórios e opiniões
    def _window_deaths(self, vi, m0, m1, causes=None):
        return sum(1 for p in self.people if p.d is not None and m0 < p.d <= m1 and p.v == vi
                   and (causes is None or p.cause in causes))

    def _jobs_now(self, vi, m):
        return Counter(p.job for p in self.alive if p.v == vi and CHILD_AGE <= p.age(m) < 66)

    def _prod(self, v, m):
        """Produtividade: grão por lavrador (sacas/ano, já sem o imposto) e valor do artesão (índice 1 = 1326)."""
        tax = 0.09 if (v.has("foral") and v.techs["foral"] <= m) else 0.12 + 0.18 * v.lord
        grain = 30.5 * v.mult("farm", m) * (1 - tax)
        craft = v.mult("craft", m) * v.mult("trade", m)
        jobs = self._jobs_now(v.idx, m)
        workers = sum(jobs.values()) or 1
        farm = (jobs["lavrador"] + jobs["pastor"] + jobs["pescador"]) / workers
        return grain, craft, farm

    def _decade(self, m):
        """Relatório de cada década: números de todas as aldeias e o balanço de Ashford."""
        y1 = START_YEAR + m // 12
        y0 = y1 - 9
        m0 = m - 120
        s = {v.key: self.stats[v.key] for v in self.villages}
        for v in self.villages:
            st = s[v.key]
            p1 = st["pop"][-1]
            p0 = st["pop"][m0] if m0 >= 0 else st["pop"][0]
            b = st["births"][-1] - (st["births"][m0] if m0 >= 0 else 0)
            d = st["deaths"][-1] - (st["deaths"][m0] if m0 >= 0 else 0)
            fome = sum(1 for h in st["hunger"][-120:] if h > 15)
            guerra = self._window_deaths(v.idx, m0, m, ("guerra", "revolta"))
            peste = self._window_deaths(v.idx, m0, m, ("peste", "varíola"))
            parts = [f"{v.name}, {y0} a {y1}. Habitantes: {p1}, eram {p0} ({'+' if p1 >= p0 else ''}{p1 - p0}). "
                     f"Na década, {b} nascimentos e {d} mortes."]
            e0 = st["e0"][-1]
            if e0:
                parts.append(f"Expectativa de vida: {e0:.0f} anos.")
            parts.append(f"Sabem ler: {st['lit'][-1]:.0f}%. Riqueza: {_n(st['wealth'][-1])} moedas por pessoa.")
            if peste:
                parts.append(f"Epidemias mataram {peste}.")
            if guerra:
                parts.append(f"Guerras e revoltas mataram {guerra}.")
            if fome:
                parts.append(f"Houve fome em {fome} meses.")
            if v.idx == VC:
                imm = sum(x for mm, a, b_, x in self.migrations if m0 < mm <= m)
                if imm:
                    parts.append(f"Chegaram {_pl(imm, 'família', 'famílias')} das vizinhas.")
            else:
                novas = [TECH_BY_KEY[k]["nome"].lower() for k, mm in v.techs.items() if m0 < mm <= m]
                pos, neg = [], []
                if novas:
                    pos.append(f"copiou de Ashford {_pl(len(novas), 'novidade', 'novidades')} ({', '.join(novas[:4])}"
                               f"{' e outras' if len(novas) > 4 else ''})")
                aid = v.since("ajuda", m0)
                if aid > 1:
                    pos.append(f"recebeu {aid:.0f} sacas de grão de Ashford")
                com = v.since("comercio", m0)
                if com > 1:
                    pos.append(f"ganhou {com:.0f} moedas no comércio com Ashford")
                fam = sum(x for mm, a, b_, x in self.migrations if m0 < mm <= m and a == v.idx)
                if fam:
                    neg.append(f"perdeu {_pl(fam, 'família, que se mudou', 'famílias, que se mudaram')} para Ashford")
                lost = v.since("concorrencia", m0)
                if lost > 1:
                    neg.append(f"deixou de ganhar {lost:.0f} moedas porque os artesãos de Ashford vendem melhor e mais barato")
                if pos:
                    parts.append("De bom: " + "; ".join(pos) + ".")
                if neg:
                    parts.append("De ruim: " + "; ".join(neg) + ".")
            self.event(m, v.idx, "relatorio", f"Relatório da década: {v.name}", " ".join(parts), cz=1.1)
        self._balanco(m, y0, y1, m0)

    def _balanco(self, m, y0, y1, m0):
        vc = self.villages[VC]
        st = self.stats["vc"]
        others = self.villages[1:]
        g1, c1, f1 = self._prod(vc, m)
        ref = getattr(self, "_prod_ref", None)
        if ref is None:
            ref = self._prod_ref = (30.5 * (1 - (0.12 + 0.18 * 0.55)), 1.0, 0.81)
        prev = getattr(self, "_prod_prev", ref)
        self._prod_prev = (g1, c1, f1)
        g_nb = sum(self._prod(v, m)[0] for v in others) / 3
        c_nb = sum(self._prod(v, m)[1] for v in others) / 3
        parts = [f"Balanço de Ashford, {y0} a {y1}."]
        parts.append(f"Cada lavrador colhe {g1:.0f} sacas por ano, já descontado o imposto: "
                     f"{_n(g1 / ref[0])} vezes o que colhia em 1326 e {_n(g1 / g_nb)} vezes a média das vizinhas.")
        parts.append(f"Só {f1 * 100:.0f}% dos adultos ainda trabalham no campo (eram {ref[2] * 100:.0f}%); "
                     f"os outros viraram artesãos, mestres, enfermeiras e mercadores.")
        parts.append(f"Um artesão de Ashford produz {_n(c1)} vezes o valor de 1326 e {_n(c1 / c_nb)} vezes o de um artesão vizinho.")
        # o que só Ashford faz, e o que faz melhor
        unicos, melhores = [], []
        for t in TECHS:
            k = t["key"]
            if not t.get("produto") or not vc.has(k) or vc.techs[k] > m:
                continue
            quem = [v.name for v in others if v.has(k) and v.techs[k] <= m]
            if not quem:
                unicos.append(t["produto"])
            else:
                quem_txt = "as três vizinhas já fazem" if len(quem) == 3 else f"{_e(quem)} já {'faz' if len(quem) == 1 else 'fazem'}"
                melhores.append((vc.techs[k], f"{t['produto']} (que {quem_txt}, mas pior)"))
        if unicos:
            parts.append("Só Ashford produz: " + _e(unicos) + ".")
        if melhores:
            melhores.sort(reverse=True)
            parts.append("Ashford produz melhor: " + "; ".join(x for _, x in melhores[:5]) + ".")
        # melhoras e pioras
        up, down = [], []
        p0 = st["pop"][m0] if m0 >= 0 else 1000
        p1 = st["pop"][-1]
        (up if p1 >= p0 else down).append(f"população de {p0} para {p1}")
        e_old = st["e0"][m0] if m0 >= 0 and st["e0"][m0] else None
        e_new = st["e0"][-1]
        if e_old and e_new:
            (up if e_new >= e_old else down).append(f"expectativa de vida de {e_old:.0f} para {e_new:.0f} anos")
        l0 = st["lit"][m0] if m0 >= 0 else 0
        if st["lit"][-1] > l0 + 1:
            up.append(f"leitura de {l0:.0f}% para {st['lit'][-1]:.0f}%")
        w0 = st["wealth"][m0] if m0 >= 0 else st["wealth"][0]
        (up if st["wealth"][-1] >= w0 else down).append(f"riqueza por pessoa de {_n(w0)} para {_n(st['wealth'][-1])} moedas")
        if g1 > prev[0] * 1.02:
            up.append(f"colheita por lavrador {_n(g1 / prev[0])} vezes a da década anterior")
        fome = sum(1 for h in st["hunger"][-120:] if h > 15)
        if fome:
            down.append(f"{fome} meses de fome")
        guerra = self._window_deaths(VC, m0, m, ("guerra", "revolta"))
        if guerra:
            down.append(f"{guerra} mortos em combate")
        peste = self._window_deaths(VC, m0, m, ("peste", "varíola"))
        if peste:
            down.append(f"{peste} mortos por epidemias")
        if up:
            parts.append("Melhorou: " + "; ".join(up) + ".")
        if down:
            parts.append("Piorou: " + "; ".join(down) + ".")
        custo = {1335: "O preço do progresso: os velhos reclamam que os jovens só querem a escola, e a fumaça dos fornos "
                       "suja a roupa no varal.",
                 1345: "O preço do progresso: celeiros cheios e aço atraíram a cobiça dos vizinhos, e a aldeia vive "
                       "atrás de muralhas. O relógio da praça manda nas horas de quem antes só obedecia ao sol.",
                 1355: "O preço do progresso: a vila cresceu tanto com os que chegaram de fora que já falta terra perto "
                       "do rio, e os aluguéis sobem. A quarentena deixou mágoas em Ferrybridge.",
                 1365: "O preço do progresso: a pólvora de Ashford agora está nos exércitos do Rei, e a vila depende "
                       "do comércio com quem antes temia. A máquina a vapor engole lenha de três bosques.",
                 1375: "O preço do progresso: Ashford é rica, mas as vizinhas a olham com um misto de gratidão e "
                       "ressentimento. Ninguém sabe ainda o que a máquina a vapor vai fazer com o mundo."}.get(y1)
        if custo:
            parts.append(custo)
        self.event(m, VC, "balanco", f"Balanço de Ashford: {y0}–{y1}", " ".join(parts), cz=0.9)

    def _impactos(self, v, m, desde):
        """Frase curta com números de impactos bons e ruins de Ashford numa vizinha, desde o mês 'desde'."""
        fam = sum(x for mm, a, b_, x in self.migrations if desde < mm <= m and a == v.idx)
        lost = v.since("concorrencia", desde)
        aid = v.since("ajuda", desde)
        com = v.since("comercio", desde)
        nt = sum(1 for mm in v.techs.values() if mm <= m)
        bits = []
        if nt:
            bits.append(f"já copiou {_pl(nt, 'novidade', 'novidades')} de Ashford")
        if com > 1:
            bits.append(f"ganhou {com:.0f} moedas no comércio")
        if aid > 1:
            bits.append(f"recebeu {aid:.0f} sacas de grão")
        if fam:
            bits.append(f"viu {_pl(fam, 'família partir', 'famílias partirem')} para Ashford")
        if lost > 1:
            bits.append(f"perdeu {lost:.0f} moedas para os artesãos de Ashford")
        return (f"Pelas contas de {v.name}, a vila " + _e(bits) + ".") if bits else ""

    def _view(self, m, vi):
        """O que uma aldeia vizinha pensa de Ashford, e o que o seu senhor decide fazer."""
        v = self.villages[vi]
        vc = self.villages[VC]
        y = START_YEAR + m // 12
        g_vc, c_vc, _ = self._prod(vc, m)
        g_v, c_v, _ = self._prod(v, m)
        rg = g_vc / max(1e-6, g_v)
        e_vc, e_v = self.stats["vc"]["e0"][-1], self.stats[v.key]["e0"][-1]
        lit_vc = self.stats["vc"]["lit"][-1]
        imp = self._impactos(v, m, -1)
        T = self.tags
        txt = None
        if vi == PN:
            alive_baron = T["rodrigo"].d is None
            if y < 1331:
                txt = (f"Em Blackmoor, os meirinhos contam ao Barão Roderick que em Ashford cada lavrador colhe {_n(rg)} vezes "
                       "o que colhem os servos dele. O barão não acredita em engenhos; acredita em bruxaria e em celeiros "
                       "alheios. Diretriz do barão: vigiar os caminhos e proibir os servos de irem à feira de Ashford.")
            elif y < 1336:
                txt = ("Os servos de Blackmoor comparam em voz baixa: em Ashford as crianças sobrevivem, o senhor leva menos "
                       "e o pão é branco. O barão manda enforcar um homem que tentou fugir com a família e decide que, se não "
                       "pode ter o feiticeiro, terá o grão dele. Diretriz: preparar os cavaleiros.")
            elif y < 1347:
                txt = (f"O barão está humilhado e endividado. Em segredo, o seu intendente compra em Ashford foices de aço e "
                       f"sabão, porque os servos de Blackmoor morrem mais e rendem menos: a expectativa de vida lá é de "
                       f"{e_v or 0:.0f} anos, contra {e_vc or 0:.0f} em Ashford. Diretriz: aumentar a corveia e proibir a leitura "
                       "de papéis impressos.")
            elif y < 1358:
                txt = ("Depois da peste, nas tavernas de Blackmoor circulam às escondidas cartilhas impressas em Ashford. "
                       "Os servos aprendem a contar e descobrem quanto o barão leva. O barão responde com o chicote. "
                       "Diretriz: dobrar a guarda e prender quem tiver papel em casa.")
            elif v.revolt == "vitoria":
                txt = (f"O conselho de Blackmoor, eleito depois da revolta, decide: o que Ashford faz, Blackmoor copia. "
                       f"Manda vinte jovens à escola de Ashford e contrata mestres do aço. Ainda assim, cada lavrador de lá "
                       f"colhe só {1 / rg:.0%} do que colhe um de Ashford. Diretriz: alcançar Ashford em uma geração.")
            elif alive_baron:
                txt = ("O barão venceu a revolta, mas ficou sem braços para lavrar. Engole o orgulho e manda um emissário a "
                       "Ashford pedir arados e sementes de trevo, a crédito. Diretriz: trégua comercial, nenhum livro.")
        elif vi == RB:
            lady = T["matilda"].d is None
            senhor = "Lady Matilda" if lady else "Sir Robert Fenwick, filho de Lady Matilda,"
            if y < 1333:
                txt = ("Em Ferrybridge, Lady Matilda percebe as barcaças de trigo de Ashford passando pela ponte. A portagem "
                       "enche os cofres dela. Diretriz da senhora: baixar a portagem para os mercadores de Ashford e mandar "
                       "Hugh Boatwright aprender as contas de Daniel.")
            elif y < 1338:
                txt = ("As tecelãs de Ferrybridge vão ao castelo de Lady Matilda reclamar: o pano de Ashford chega mais fino "
                       "e mais barato e ninguém compra mais o delas. A senhora proíbe pano de fora na feira por um ano. "
                       "Depois desiste: manda comprar rodas de fiar em Ashford.")
            elif y < 1347:
                txt = (f"Ferrybridge vive de levar e trazer o que Ashford produz, e Lady Matilda ficou rica com isso. Mas "
                       f"os jovens mais espertos vão estudar em Ashford e não voltam. Diretriz da senhora: dar terra a quem "
                       f"ficar e abrir uma escola própria, com mestre pago por ela.")
            elif y < 1356:
                txt = (f"{senhor} viu Ferrybridge perder um terço da gente na peste enquanto Ashford, com a quarentena que "
                       "tanto ofendeu os barqueiros, quase não perdeu ninguém. A raiva vira respeito. Diretriz: copiar a "
                       "quarentena, os gatos e os celeiros de pedra, e assinar com Ashford a Liga do Rio.")
            else:
                txt = (f"{senhor} pensa como um mercador: Ashford é o cliente, o fornecedor e o concorrente de Ferrybridge. "
                       "Os barcos levam tecido, aço, livros e vidro de Ashford até York, e voltam com sal e lã. Diretriz: "
                       "construir um cais maior e cobrar menos do que os portos rivais.")
        elif vi == MA:
            abade = "o Abade Godfrey" if T["goncalo"].d is None else "o novo Abade Lambert"
            if y < 1335:
                txt = ("O Abade Godfrey manda dois monges observarem a escola de Ashford. Eles voltam assustados: os filhos "
                       "dos lavradores aprendem em meses o que os noviços levam anos. Godfrey fica dividido entre o medo pela "
                       "autoridade da Igreja e o fascínio pela razão. Diretriz: abrir a biblioteca da abadia a três meninos da aldeia.")
            elif y < 1342:
                txt = ("Os copistas de Highcombe perderam as encomendas: um livro impresso em Ashford custa um vigésimo de um "
                       "manuscrito. Alguns monges pedem ao bispo que queime a prensa. O Abade Godfrey proíbe e escreve na "
                       "crônica da abadia: se Deus deu ao homem a razão, não é pecado usá-la. Diretriz: os monges aprendem a imprimir.")
            elif y < 1356:
                txt = (f"A abadia enterrou monges e servos na peste. {_cap(abade)} pergunta a Daniel por que Deus poupou "
                       "Ashford. Daniel responde que foi o sabão. O abade fica em silêncio e, no dia seguinte, manda ferver "
                       "a água do mosteiro. Diretriz: mandar os doentes da abadia ao hospital de Ashford.")
            elif y < 1365:
                txt = (f"{_cap(abade)} desconfia de Ashford: a escola de medicina tem mais alunos que a abadia tem noviços, "
                       f"e {lit_vc:.0f}% dos moradores de lá leem a Bíblia sem precisar de padre. Diretriz: exigir dízimo dos "
                       "estudantes e mandar um monge vigiar o que se ensina.")
            else:
                txt = (f"Em Highcombe, {abade} faz as contas: o dízimo caiu, mas a abadia nunca teve tantos livros. Os monges "
                       "agora imprimem cartilhas e vendem a Ashford. Diretriz: a abadia vira escola, ou fica para trás.")
        if txt:
            if imp:
                txt += " " + imp
            self.event(m, vi, "opiniao", f"O que pensam em {v.name}", txt, cz=1.3)

    VIEWS = [(M(1329, 9), PN), (M(1330, 6), RB), (M(1332, 9), MA), (M(1333, 4), PN), (M(1335, 6), RB),
             (M(1338, 7), MA), (M(1340, 6), PN), (M(1342, 6), RB), (M(1350, 9), RB), (M(1352, 6), MA),
             (M(1355, 6), PN), (M(1358, 10), PN), (M(1361, 6), MA), (M(1362, 6), RB), (M(1367, 6), MA),
             (M(1368, 9), PN), (M(1370, 6), RB)]

    # ------------------------------------------------------------------ roteiro
    def _men(self, vi, m, n, min_age=16, max_age=50):
        ps = [p for p in self.alive if p.v == vi and p.sex == "M" and min_age <= p.age(m) <= max_age
              and p.d is None and p.protect <= m]
        self.rnd.shuffle(ps)
        return ps[:max(0, n)]

    def _army(self, vi, m):
        return self.stats[VILLAGES[vi]["key"]]["army"][-1] if self.stats[VILLAGES[vi]["key"]]["army"] else 100

    def _battle(self, m, att, dfn, att_force, def_force, name, extra_att=0, gun=False):
        rnd = self.rnd
        a = att_force + extra_att
        d = def_force
        pwin_def = d ** 1.6 / (d ** 1.6 + a ** 1.6)
        win = rnd.random() < pwin_def
        loss_def = int(len(self._men(dfn, m, 9999)) * (0.025 if win else 0.08) * (0.6 if gun else 1))
        loss_att = int(len(self._men(att, m, 9999)) * (0.09 if win else 0.03) * (1.6 if gun else 1)) if att >= 0 else 0
        for p in self._men(dfn, m, loss_def):
            self._kill(p, m, "guerra")
            self.villages[dfn].war_deaths += 1
        if att >= 0:
            for p in self._men(att, m, loss_att):
                self._kill(p, m, "guerra")
                self.villages[att].war_deaths += 1
        self.wars.append({"a": m - 1, "z": m + 1, "from": att, "to": dfn, "n_att": int(a / 2.5), "n_def": int(d / 2.5),
                          "win": "def" if win else "att", "gun": gun, "name": name})
        return win, loss_def, loss_att

    def _script(self, m):
        rnd = self.rnd
        vc = self.villages[VC]
        T = self.tags
        if m == M(1326, 4):
            d = self._new_person(VC, "M", M(1326, 4) - 34 * 12 - 3, first="Daniel", last="Prado")
            d.tag = "viajante"
            d.protect = 10**9
            d.lit = 0
            d.vac = True
            self._set_job(d, "viajante", m)
            self.alive.append(d)
            self.tags["viajante"] = d
            self.event(m, -1, "inicio", "Quatro aldeias, quatro senhores",
                       "Norte da Inglaterra, 1326. No vale do rio vivem quatro aldeias de mil almas cada uma, e cada uma "
                       "tem o seu senhor. Ashford, de lavradores, pertence a Sir Walter Ashby, um cavaleiro velho e cheio "
                       "de dívidas. Blackmoor é do Barão Roderick, que governa do castelo na charneca com mão de ferro. "
                       "Ferrybridge, dos barqueiros, é da viúva Lady Matilda, que vive da portagem da ponte. Highcombe é "
                       "terra da abadia, e o seu senhor é o Abade Godfrey. Só uma delas vai receber o futuro. "
                       "As outras vão nos mostrar como teria sido sem ele.", cv=-1, cz=0.45)
            self.event(m, VC, "chegada", "O viajante chega",
                       "Abril de 1326. Depois de uma tempestade fora de época, os lavradores de Ashford encontram "
                       "no campo de centeio um homem de roupas estranhas, com uma mochila e um objeto de vidro que "
                       "acende sozinho. Ele diz se chamar Daniel Prado, engenheiro brasileiro, e afirma vir do ano de 2026.")
        if m == M(1326, 5):
            self.event(m, VC, "historia", "Solto pela curandeira",
                       "Daniel passa um mês preso no celeiro, acusado de espionagem e bruxaria. A curandeira Agnes "
                       "convence o Padre Anselm a soltá-lo para tratar uma criança com diarreia. A criança vive.")
        if m == M(1326, 10):
            d = T["viajante"]
            self._set_plot(d, self.traveler_plot, m)
            self.occ[self.traveler_plot] += 1
            self.event(m, VC, "historia", "Uma casa para o estrangeiro",
                       "Os moradores erguem para Daniel uma cabana na beira da praça. Ele aprende o inglês "
                       "antigo da aldeia e ensina, em troca, coisas que ninguém entende de onde vêm.", nar=0)
        if m == M(1329, 5):
            d, i = T["viajante"], T["ines"]
            d.sp, i.sp = i.id, d.id
            if i.plot >= 0:
                self.occ[i.plot] -= 1
            self._set_plot(i, self.traveler_plot, m)
            self.occ[self.traveler_plot] += 1
            for p in self.alive:  # filhos de Agnes vão junto, se houver
                if p.mo == i.id and p.age(m) < 14 and p.d is None:
                    self.occ[p.plot] -= 1
                    self._set_plot(p, self.traveler_plot, m)
                    self.occ[self.traveler_plot] += 1
            self.event(m, VC, "historia", "Daniel e Agnes",
                       "Daniel casa com Agnes, a curandeira, na porta da igreja. O Padre Anselm celebra de cara amarrada.")
        for (when, first, sex, key) in ((M(1330, 8), "Clara", "F", "clara"), (M(1333, 6), "Thomas", "M", "tome"),
                                        (M(1337, 2), "Arthur", "M", "afonso")):
            if m == when:
                c = self._child(T["ines"], T["viajante"], m, first=first, sex=sex, tag=key)
                c.protect = 10**9 if key != "afonso" else 10**9
                T[key] = c
                self.event(m, VC, "familia", f"Nasce {first}",
                           f"Nasce {first} Prado, {'filha' if sex == 'F' else 'filho'} de Daniel e Agnes. Daniel lava as mãos três vezes antes de {'pegá-la' if sex == 'F' else 'pegá-lo'}.",
                           nar=1 if key == "clara" else 0)
        self._senhores(m)
        if m == M(1341, 7):
            self._kill(T["afonso"], m, "febre (infecção)")
            self.event(m, VC, "familia", "A morte de Arthur",
                       "Arthur, o caçula de Daniel, morre de uma infecção aos quatro anos. Daniel sabe que em 2026 "
                       "um comprimido o salvaria, e promete encontrar o bolor que cura.")
        if m == M(1341, 12):
            self._kill(T["anselmo"], m, "velhice")
        if m == M(1338, 11):
            self.event(m, VC, "conflito", "Acusação de heresia",
                       "O bispo manda investigar o estrangeiro que imprime livros sem licença e fala de bichos invisíveis "
                       "na água. O Abade Godfrey, de Highcombe, defende Daniel: diz que tudo o que ele ensina está de "
                       "acordo com a razão que Deus deu aos homens. A aldeia inteira assina, com o polegar, um pedido de clemência. "
                       "Daniel é absolvido, mas proibido de falar do céu e dos planetas.")
            self.say(m, "O bispo me perguntou se a Terra gira em volta do Sol. Respondi que gira em volta de quem paga o "
                        "dízimo. Riram. Me salvei por uma piada. Galileu não teve a mesma sorte.")
        if m == M(1355, 3):
            self._kill(T["bento"], m, "velhice")
            self.event(m, VC, "historia", "Morre Mestre Bennet",
                       "Morre Bennet, o ferreiro que transformou os desenhos de Daniel em ferro e aço.", nar=0)
        if m == M(1360, 2):
            self._kill(T["goncalo"], m, "velhice")
            self.event(m, MA, "historia", "Morre o Abade Godfrey",
                       "Morre o Abade Godfrey, de Highcombe, amigo de Daniel e defensor dos livros impressos.", nar=0)
        if m == M(1371, 10):
            d = T["viajante"]
            self._kill(d, m, "velhice")
            self.event(m, VC, "morte_viajante", "A morte de Daniel Prado",
                       f"Em outubro de 1371, aos 79 anos, morre Daniel Prado, o homem que veio de 2026. Foram 45 anos em "
                       f"Ashford. Estima-se que suas ideias evitaram cerca de {round(self.saved_lives, -1):.0f} mortes "
                       f"na aldeia. Ele nunca voltou ao seu tempo. Foi enterrado ao lado de Agnes e de Arthur.")
        if m == M(1372, 6):
            self._building(VC, "estatua", vc.site["center"][0] - 10, vc.site["center"][1] - 1, 3, 3, m)
            self.event(m, VC, "historia", "A estátua",
                       "Ashford ergue na praça uma estátua de Daniel, de óculos e com um livro na mão. "
                       "Clara pede que a placa diga apenas: 'Ele ensinou a lavar as mãos'.")

        # --- guerras e crises
        if m == M(1334, 6):
            att = self._army(PN, m) * 0.45
            dfn = self._army(VC, m) * 0.7
            win, ld, la = self._battle(m, PN, VC, att, dfn, "Ataque do Barão Roderick")
            if win:
                self.event(m, VC, "guerra", "O ataque do Barão",
                           f"O Barão Roderick ataca Ashford de surpresa para saquear os celeiros. A paliçada aguenta. "
                           f"Os cavaleiros recuam deixando {la} mortos; a aldeia perde {ld} homens. Servos de Blackmoor "
                           f"começam a fugir para o vale.")
                self.villages[PN].contact *= 0.9
                self.say(m, f"Defendemos a aldeia. Perdemos {ld}. Enterrei homens que eu tinha ensinado a ler. "
                            "Eu, que nunca briguei na escola, desenhei a paliçada que matou gente.")
            else:
                vc.food *= 0.6
                vc.wealth *= 0.5
                burn = [pid for pid in vc.plots if self.occ[pid] > 0][-12:]
                self.fires.append({"m": m, "plots": burn})
                self.event(m, VC, "guerra", "O saque de Ashford",
                           f"Os cavaleiros do Barão Roderick rompem a paliçada, queimam doze casas e levam metade do grão. "
                           f"Morrem {ld} homens de Ashford. O barão impõe um tributo anual.")
                vc.lord = 0.85
                self.say(m, "Perdemos. Eu ensinei a fazer celeiros cheios e esqueci que celeiro cheio atrai lobo.")
        if m == M(1337, 5):
            self.event(m, -1, "epidemia", "A varíola",
                       "A varíola chega ao vale. Em Blackmoor, Ferrybridge e Highcombe, as crianças morrem às dezenas. "
                       "Em Ashford, as crianças vacinadas brincam na praça. Mães de outras aldeias caminham dias "
                       "para pedir a 'marca da vaca' para os filhos.", cv=MA, cz=1.2)
        if m == M(1337, 7):
            n = {}
            for vi in (RB, MA):
                kids = [p for p in self.alive if p.v == vi and p.age(m) < 12 and not p.vac]
                rnd.shuffle(kids)
                for p in kids[:int(len(kids) * 0.45)]:
                    p.vac = True
                n[vi] = int(len(kids) * 0.45)
                self.villages[vi].contact = min(2.5, self.villages[vi].contact * 1.1)
            self.event(m, VC, "interacao", "A marca da vaca para os vizinhos",
                       f"Daniel e Agnes vacinam na praça de Ashford {n[RB]} crianças de Ferrybridge e {n[MA]} de Highcombe. "
                       "Lady Matilda manda barcos buscar as mães; o Abade Godfrey vem em pessoa e é o primeiro a estender o braço. "
                       "Em Blackmoor, o Barão Roderick proíbe: diz que pus de vaca é coisa do diabo. As crianças dele "
                       "continuam a morrer.", cv=VC, cz=1.6)
        if m == M(1338, 9):
            pox = {v.name: sum(1 for p in self.people if p.cause == "varíola" and p.v == v.idx) for v in self.villages}
            self.event(m, -1, "epidemia", "O saldo da varíola", cv=-1, cz=0.45, text=
                       "A varíola vai embora. Mortes: " + ", ".join(f"{k} {n}" for k, n in pox.items()) + ".")
        if m == M(1344, 5):
            att = self._army(PN, m) * 0.6
            dfn = self._army(VC, m) * 0.7 * 2.4  # a pólvora entra no meio do cerco
            win, ld, la = self._battle(m, PN, VC, att, dfn, "Cerco de Ashford", extra_att=260, gun=True)
            self.wars[-1]["z"] = m + 2
            if win:
                self.event(m, VC, "guerra", "O cerco de Ashford",
                           f"O Barão Roderick e o Conde de Dunmere cercam Ashford com quase mil homens: exigem que "
                           f"entreguem o feiticeiro. Por três semanas a aldeia resiste. Então os canhões de Daniel "
                           f"disparam pela primeira vez na história da Inglaterra. O exército foge. Mortos: {la} atacantes, "
                           f"{ld} defensores.")
                self.say(m + 1, "Fiz pólvora. Eu jurei que nunca faria. Agora ela existe aqui setenta anos antes do que "
                                "existiria. Salvei Ashford hoje e talvez tenha condenado o mundo amanhã.")
                self.villages[PN].lord = 1.0
            else:
                vc.wealth *= 0.4
                self.event(m, VC, "guerra", "A queda do cerco",
                           f"Mesmo com a pólvora, Ashford não resiste ao cerco. Daniel se entrega para salvar a aldeia "
                           f"e passa um ano preso em Blackmoor, até o Abade Godfrey pagar o resgate com livros impressos. "
                           f"Morreram {ld} defensores.")
                self.say(m + 1, "Me entreguei. Ver a aldeia queimar por minha causa era pior que a cela.")
        if m == M(1346, 9):
            self.event(m, -1, "fome", "O ano sem colheita", cv=PN, cz=1.2, text=
                       "Chove o verão inteiro e o trigo apodrece no pé. É o pior ano em décadas. Os celeiros de pedra "
                       "e a rotação de culturas seguram Ashford; as vizinhas comem as sementes do ano seguinte.")
        if m == M(1348, 4):
            self.event(m, -1, "peste", "A Peste Negra", cv=RB, cz=1.4, text=
                       "Abril de 1348. Um barco chega a Ferrybridge com marinheiros cobertos de ínguas negras. A Peste "
                       "Negra, que já matou um terço da Europa, entra no vale. Daniel manda fechar os portões de Ashford.")
        if m == M(1348, 9):
            i = T["ines"]
            self._kill(i, m, "peste")
            self.event(m, VC, "familia", "A morte de Agnes",
                       "Agnes, que foi a Ferrybridge tratar os doentes da peste, volta com febre. Morre em três dias, "
                       "pedindo que ninguém a toque sem luvas. Ashford chora a mulher que fez o primeiro hospital.")
        if m == M(1349, 10):
            res = []
            for v in self.villages:
                n = sum(1 for p in self.people if p.cause == "peste" and p.v == v.idx)
                pop0 = self.stats[v.key]["pop"][PLAGUE_START[v.idx] - 1]
                res.append(f"{v.name} perdeu {n} pessoas, {100 * n / max(1, pop0):.0f}% da população")
            self.event(m, -1, "peste", "O saldo da peste", cv=-1, cz=0.45, text=
                       "A peste vai embora. " + "; ".join(res) + ". Os mapas da Europa nunca registrarão uma aldeia "
                       "tão poupada quanto Ashford.")
            self.say(m, "Acabou. Os números que o Thomas me trouxe: nós perdemos pouco, os outros perderam um terço. "
                        "A diferença foram ratos, sabão e quarenta dias de espera. E Agnes não está aqui para ver.")
        if m == M(1350, 3):
            self.event(m, -1, "social", "Depois da peste", cv=PN, cz=1.2, text=
                       "Depois da peste faltam braços em todo o vale. Os servos sobreviventes de Blackmoor exigem "
                       "salário; o barão responde com chicote. Famílias inteiras atravessam o rio à noite rumo a Ashford.")
            self.villages[PN].lord = 1.0
        if m == M(1358, 5):
            pn = self.villages[PN]
            pop_now = self.stats["pn"]["pop"][-1]
            lost = 1 - pop_now / VILLAGES[PN]["pop"]
            p_success = min(0.85, 0.35 + lost * 0.9 + (0.15 if vc.has("polvora") else 0))
            success = rnd.random() < p_success
            if success:
                pn.revolt = "vitoria"
                pn.lord = 0.35
                pn.contact = 1.6
                self._kill(T["rodrigo"], m, "revolta")
                for p in self._men(PN, m, int(len(self._men(PN, m, 9999)) * 0.03)):
                    self._kill(p, m, "revolta")
                self.event(m, PN, "revolta", "A revolta de Blackmoor",
                           "Os servos de Blackmoor se levantam com foices de aço compradas em Ashford. O Barão Roderick "
                           "morre na escada do castelo. Blackmoor pede para entrar na Liga do Vale e escolhe um conselho.")
                self.say(m, "O barão que quis me queimar morreu pelas foices que o Bennet forjou. Não sinto alegria. "
                            "Sinto que a história está correndo mais rápido do que eu consigo acompanhar.")
            else:
                pn.revolt = "derrota"
                dead = self._men(PN, m, int(len(self._men(PN, m, 9999)) * 0.08))
                for p in dead:
                    self._kill(p, m, "revolta")
                self.event(m, PN, "revolta", "A revolta esmagada",
                           f"Os servos de Blackmoor se revoltam, mas os cavaleiros do barão os esmagam. {len(dead)} "
                           f"homens são enforcados nas árvores da estrada. Quem sobra foge para Ashford.")
                pn.contact *= 0.8
            self.wars.append({"a": m, "z": m + 1, "from": PN, "to": PN, "n_att": 60, "n_def": 30,
                              "win": "att" if success else "def", "gun": False, "name": "Revolta de Blackmoor"})
        if m == M(1363, 4):
            casualties = {}
            for v in self.villages:
                frac = 0.25 if v.idx != PN else 0.35
                men = self._men(v.idx, m, 9999, 18, 40)
                sent = int(len(men) * frac)
                mort = 0.08 if v.has("polvora") and v.has("aco") else 0.3 if v.idx != PN else 0.22
                dead = men[:int(sent * mort)]
                for p in dead:
                    self._kill(p, m, "guerra")
                    v.war_deaths += 1
                casualties[v.name] = (sent, len(dead))
            self.wars.append({"a": m - 2, "z": m + 3, "from": -1, "to": VC, "n_att": 0, "n_def": 0, "win": "def",
                              "gun": True, "name": "Guerra do Rei", "march": True})
            self.event(m, -1, "guerra", "A Guerra do Rei",
                       "O Rei convoca o vale para a guerra contra os escoceses, na fronteira do norte. "
                       + "; ".join(f"{k} manda {s} homens e perde {d}" for k, (s, d) in casualties.items())
                       + ". Os canhões de Ashford decidem a batalha, e com eles a pólvora se espalha por toda a Inglaterra.")
            self.say(m, "O Rei quer canhões. Eu tentei esconder; Thomas diz que, se não dermos, eles virão buscar. "
                        "A pólvora escapou da minha mão. Começou, cem anos antes, a era dos canhões.")
        if m == M(1364, 1):
            self.event(m, VC, "historia", "Carta régia",
                       "Em troca da vitória, o Rei concede a Ashford uma feira franca e o título de vila notável. "
                       "Mercadores de Londres e de Flandres passam a frequentar a feira.", nar=0)
            for v in self.villages:
                v.contact = min(2.5, v.contact * 1.2)
        if m == M(1375, 12):
            pass

    def _epilogo(self, m):
        st = {v.key: self.stats[v.key] for v in self.villages}
        lines = []
        for v in self.villages:
            s = st[v.key]
            lines.append(f"{v.name}: {s['pop'][-1]} habitantes, {s['lit'][-1]:.0f}% sabem ler, "
                         f"expectativa de vida de {s['e0'][-1] or 0:.0f} anos")
        pn = self.villages[PN]
        self.event(m, -1, "fim", "Cinquenta anos depois",
                   "Dezembro de 1375. Cinquenta anos depois da tempestade, as quatro aldeias que começaram iguais, com "
                   "mil pessoas cada uma, já não se parecem. " + "; ".join(lines) + ". "
                   "Ashford tem escola, hospital, imprensa, aço e uma máquina a vapor, e nenhum senhor: governa-se por "
                   "conselho. " + ("Blackmoor derrubou o seu barão e corre atrás. " if pn.revolt == "vitoria" else
                                   "Blackmoor ainda obedece ao barão, mas compra arados de Ashford. ") +
                   "Ferrybridge enriqueceu levando o que Ashford produz, e Highcombe trocou a pena pela prensa. "
                   "O vale ainda é medieval, mas o século XIV já não é o mesmo da história que Daniel aprendeu. "
                   "O futuro chegou mais cedo, com tudo de bom e de terrível que ele traz.", cv=-1, cz=0.45)

    def _senhores(self, m):
        """Os senhores feudais de cada aldeia e as interações (boas e ruins) entre as aldeias."""
        T = self.tags
        vc = self.villages[VC]
        if m == M(1326, 6):
            self.event(m, VC, "senhor", "Sir Walter e o objeto de vidro",
                       "Sir Walter Ashby, senhor de Ashford, manda chamar o estrangeiro ao solar. Tem 50 anos, uma armadura "
                       "que já não lhe serve e dívidas com banqueiros florentinos. Fica com o celular de Daniel para o seu "
                       "tesouro e, em troca, promete protegê-lo do bispo. Daniel aceita: precisa de um senhor que o deixe trabalhar.",
                       cv=VC)
        if m == M(1328, 10):
            self.event(m, VC, "senhor", "A parte do senhor",
                       f"A colheita de Ashford cresce {(vc.mult('farm', m) - 1) * 100:.0f}% e Sir Walter quer dobrar a parte "
                       "dele. Daniel faz as contas na frente do senhor: se ele levar menos, a aldeia planta mais e ele ganha mais "
                       "no fim. Sir Walter mantém o imposto e, em troca, cede o celeiro velho para uma escola.", cv=VC)
        if m == M(1330, 3):
            self.event(m, -1, "interacao", "Notícias correm o vale",
                       "Na feira de Ferrybridge só se fala de Ashford: do trigo que dobrou, das crianças que não morrem, do "
                       "estrangeiro que fala com os bois. Lady Matilda manda o mercador Hugh Boatwright ver de perto. O Barão "
                       "Roderick manda um espião. O Abade Godfrey manda dois monges com papel e tinta.", cv=RB, cz=1.3)
        if m == M(1334, 9):
            pn = self.villages[PN]
            fam = sum(x for mm, a, b_, x in self.migrations if mm <= m and a == PN)
            self.event(m, PN, "interacao", "Fugitivos de Blackmoor",
                       f"Depois do ataque, {fam or 'algumas'} famílias de servos de Blackmoor já atravessaram a charneca para "
                       "viver em Ashford. Pela lei, Sir Walter devia devolvê-las ao barão. Ele não devolve: diz que um ano e um "
                       "dia em Ashford tornam qualquer homem livre. Para Ashford é gente que chega; para Blackmoor, braços que "
                       "fogem e terra que fica sem lavrar.", cv=PN, cz=1.2)
        if m == M(1336, 6):
            self.event(m, VC, "senhor", "Sir Walter paga as dívidas",
                       "Sir Walter leva carroças de tecido de Ashford à feira de York e volta com as dívidas pagas. Pela primeira "
                       "vez na vida, o velho cavaleiro é rico. Vira o maior defensor de Daniel na corte do xerife: "
                       "quem toca no meu engenheiro, diz ele, toca no meu bolso.", cv=VC)
        if m == M(1338, 2):
            lost = self.villages[RB].since("concorrencia", -1)
            self.event(m, RB, "interacao", "O pano de Ashford",
                       f"Em Ferrybridge, as tecelãs quebram uma roda de fiar trazida de Ashford na praça. Dizem que o pano barato "
                       f"do vizinho tira o pão das filhas delas; a vila já deixou de ganhar {lost:.0f} moedas. Lady Matilda manda "
                       "prender as cabeças do motim e, no mesmo dia, encomenda vinte rodas de fiar para a vila.", cv=RB, cz=1.4)
        if m == M(1342, 9):
            self.event(m, VC, "interacao", "Doentes de fora",
                       "O hospital de Agnes recebe doentes de Ferrybridge e de Highcombe todas as semanas. Ninguém paga: o "
                       "conselho de Ashford discute se deve cobrar. Daniel diz que uma febre não pergunta de que aldeia a "
                       "pessoa é. Os vizinhos começam a chamar Ashford de vila das enfermeiras.", cv=VC, cz=1.6)
        if m == M(1344, 5) + 1:
            self.event(m, VC, "senhor", "O último combate de Sir Walter",
                       "Sir Walter, com 68 anos, veste a armadura velha e comanda os portões durante o cerco. Diz a Daniel que "
                       "esperou a vida inteira por uma batalha que valesse a pena.", nar=0, cv=VC)
        if m == M(1347, 11):
            self.event(m, RB, "interacao", "A quarentena ofende Ferrybridge",
                       "Ashford manda os barqueiros de Ferrybridge esperarem quarenta dias no lazareto antes de entrar. "
                       "Lady Matilda toma como ofensa e ameaça fechar a ponte aos mercadores de Ashford. Daniel manda dizer: "
                       "senhora, daqui a um ano vai me agradecer. O comércio entre as duas vilas cai pela metade.", cv=RB, cz=1.3)
            self.villages[RB].contact *= 0.85
        if m == M(1348, 11):
            mt = T["matilda"]
            self._kill(mt, m, "peste")
            self.event(m, RB, "senhor", "Morre Lady Matilda",
                       "A peste entra no castelo de Ferrybridge e leva Lady Matilda. O filho, Sir Robert Fenwick, enterra a "
                       "mãe e, no mesmo mês, manda copiar tudo o que Ashford fez: gatos, celeiros de pedra e quarenta dias de "
                       "espera para quem chega.", cv=RB, cz=1.4)
        if m == M(1350, 11):
            w = T["walter"]
            self._kill(w, m, "velhice")
            self.event(m, VC, "senhor", "Morre Sir Walter",
                       "Morre Sir Walter Ashby, aos 74 anos, rico e sem dívidas. O filho, Sir Edmund, vive em Londres e não "
                       "quer saber de aldeia: só de rendas. Daniel percebe que Ashford pode comprar a própria liberdade.", cv=VC)
        if m == M(1356, 9):
            self.event(m, -1, "interacao", "A Liga do Rio",
                       "Ashford e Ferrybridge assinam a Liga do Rio: pesos e medidas iguais, nenhuma portagem entre as duas, "
                       "e ajuda mútua na fome e na peste. Highcombe entra no ano seguinte. Blackmoor fica de fora, isolada "
                       "na charneca.", cv=RB, cz=1.0)
            self.villages[RB].contact = min(2.5, self.villages[RB].contact * 1.25)
            self.villages[MA].contact = min(2.5, self.villages[MA].contact * 1.15)
        if m == M(1360, 4):
            self.event(m, MA, "senhor", "O novo abade",
                       "Highcombe tem um novo senhor, o Abade Lambert. Ele não conheceu Daniel jovem e não deve nada a "
                       "Ashford. Para ele, a vila vizinha é uma concorrente: tem mais alunos que a abadia tem noviços.", cv=MA)
        if m == M(1366, 8):
            self.event(m, RB, "interacao", "Fumaça no rio",
                       "A máquina a vapor de Ashford bombeia água das minas para o rio, e os pescadores de Ferrybridge "
                       "reclamam que o peixe sumiu de um trecho. O conselho de Ashford paga uma indenização e manda filtrar "
                       "a água em tanques de areia. É a primeira briga do vale por causa de uma fábrica.", cv=RB, cz=1.4)
        if m == M(1371, 11):
            self.event(m, -1, "interacao", "Os sinos do vale",
                       "Quando Daniel morre, os sinos de Highcombe tocam junto com os de Ashford. Em Ferrybridge, os barcos "
                       "baixam as velas. Em Blackmoor, quem aprendeu a ler numa cartilha de Ashford acende uma vela.",
                       cv=MA, cz=1.2)

    # ------------------------------------------------------------------ exportação
    def export(self) -> dict:
        def life(p):
            return [p.id, p.first, p.last, p.sex, p.b, p.d, p.cause, p.fa, p.mo, p.sp,
                    [x for r in p.res for x in r], [x for j in p.jobs for x in j], p.lit, p.tag]
        plots = []
        for pl in self.plots:
            plots.append([pl["x"], pl["y"], pl["v"], [x for iv in pl["iv"] for x in iv], pl["up"], pl["sp"]])
        vill = []
        for v, site in zip(self.villages, self.map["villages"]):
            vill.append({"key": v.key, "name": v.name, "kind": v.kind, "desc": v.spec["desc"],
                         "center": site["center"], "plaza": site["plaza"], "street0": site["street0"],
                         "river": site["river"], "techs": v.techs, "pop0": v.spec["pop"], "senhor": v.spec["senhor"]})
        return {
            "start": START_YEAR, "months": MONTHS, "seed": self.seed,
            "map": {"w": len(self.map["tiles"][0]), "h": len(self.map["tiles"]), "tiles": encode_tiles(self.map["tiles"]),
                    "roads": self.map["roads"]},
            "villages": vill,
            "techs": [{"key": t["key"], "nome": t["nome"], "m": t["m"], "texto": t["texto"], "vida": t.get("vida")}
                      for t in TECHS],
            "plots": plots, "buildings": self.buildings, "walls": self.walls, "wars": self.wars,
            "fires": self.fires, "caravans": self.caravans, "migrations": self.migrations,
            "people": [life(p) for p in self.people],
            "stats": {k: dict(v) for k, v in self.stats.items()},
            "events": sorted(self.events, key=lambda e: e["m"]),
            "diary": self.diary, "traveler": self.traveler_stats,
            "weather": self.weather,
        }


def simulate(seed: int = 7, progress=None) -> dict:
    return Sim(seed).run(progress).export()
