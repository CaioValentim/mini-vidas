"""Mapa em tiles: rio, lago, florestas, estradas, lotes de casas e locais dos prédios."""
from __future__ import annotations

import math
import random

from .dados import MAP_H, MAP_W, VILLAGES

# Códigos de terreno (1 caractere por tile)
GRASS, GRASS2, FLOWER, WATER, DEEP, SAND, TREE, ROAD, BRIDGE, ROCK, PLAZA = "g", "h", "f", "w", "d", "s", "t", "r", "b", "k", "p"

RIVER = [(124, -4), (125, 25), (133, 56), (141, 90), (141, 123), (133, 157), (115, 188), (93, 215), (82, 246), (78, 288)]
LAKE = (122, 16, 17, 11)  # cx, cy, rx, ry
BLOCK = 9  # quarteirão 9x9: 2x2 lotes de 4x4 e uma rua de 1 tile


def _noise(seed: int):
    rnd = random.Random(seed)
    grid = {}

    def val(ix, iy):
        k = (ix, iy)
        if k not in grid:
            grid[k] = rnd.random()
        return grid[k]

    def n(x, y, scale):
        fx, fy = x / scale, y / scale
        ix, iy = math.floor(fx), math.floor(fy)
        tx, ty = fx - ix, fy - iy
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        a, b = val(ix, iy), val(ix + 1, iy)
        c, d = val(ix, iy + 1), val(ix + 1, iy + 1)
        return (a + (b - a) * tx) * (1 - ty) + (c + (d - c) * tx) * ty
    return n


def _river_x(y: float) -> float:
    pts = RIVER
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3 - 2 * t) * 0.5 + t * 0.5
            return x0 + (x1 - x0) * t
    return pts[-1][0]


def build_map(seed: int) -> dict:
    rnd = random.Random(seed * 7 + 3)
    noise = _noise(seed)
    W, H = MAP_W, MAP_H
    t = [[GRASS] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            n = noise(x, y, 9)
            if n > 0.72:
                t[y][x] = GRASS2
            elif n < 0.18 and rnd.random() < 0.25:
                t[y][x] = FLOWER
    # Rio
    for y in range(H):
        cx = _river_x(y) + 2.5 * math.sin(y / 6.0)
        half = 1.6 + y / H * 1.6
        for x in range(int(cx - half - 2), int(cx + half + 3)):
            if 0 <= x < W:
                dx = abs(x - cx)
                if dx <= half:
                    t[y][x] = DEEP if dx < half * 0.45 and half > 2.2 else WATER
                elif dx <= half + 1 and t[y][x] not in (WATER, DEEP):
                    t[y][x] = SAND if rnd.random() < 0.35 else t[y][x]
    # Lago
    lx, ly, rx, ry = LAKE
    for y in range(max(0, ly - ry - 2), ly + ry + 3):
        for x in range(lx - rx - 3, lx + rx + 4):
            if not (0 <= x < W and 0 <= y < H):
                continue
            wob = 1 + 0.12 * math.sin(x * 0.7) + 0.1 * math.cos(y * 0.9)
            d = math.hypot((x - lx) / rx, (y - ly) / ry) / wob
            if d < 0.6:
                t[y][x] = DEEP
            elif d < 1.0:
                t[y][x] = WATER
            elif d < 1.12 and t[y][x] not in (WATER, DEEP):
                t[y][x] = SAND
    # Rochas perto do castelo
    pcx, pcy = VILLAGES[1]["center"]
    for y in range(H):
        for x in range(W):
            if t[y][x] in (GRASS, GRASS2, FLOWER):
                d = math.hypot(x - pcx - 20, y - pcy + 8)
                if 26 < d < 60 and noise(x + 400, y, 5) > 0.74:
                    t[y][x] = ROCK

    centers = [v["center"] for v in VILLAGES]
    # Estradas (de Vale Claro para cada aldeia, e de Montealto a Ribeira)
    roads = []
    vc = centers[0]
    for i, c in enumerate(centers[1:], start=1):
        roads.append(_road(t, vc, c, rnd, wiggle=10))
    roads.append(_road(t, centers[3], centers[2], rnd, wiggle=12))

    # Florestas (longe das aldeias e estradas)
    radii = [math.sqrt(v["plots"] * 16 * 1.45 / math.pi) + 14 for v in VILLAGES]
    for y in range(H):
        for x in range(W):
            if t[y][x] not in (GRASS, GRASS2, FLOWER):
                continue
            near = min(math.hypot(x - c[0], y - c[1]) - r for c, r in zip(centers, radii))
            if near < 0:
                continue
            f = noise(x + 1000, y + 1000, 14) + min(near, 30) / 120
            if f > 0.62 and rnd.random() < 0.55 + (f - 0.62) * 2:
                t[y][x] = TREE
            elif f > 0.5 and rnd.random() < 0.04:
                t[y][x] = TREE
    # Árvores nunca encostadas em estrada
    for (x, y) in [(x, y) for y in range(H) for x in range(W) if t[y][x] in (ROAD, BRIDGE)]:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                xx, yy = x + dx, y + dy
                if 0 <= xx < W and 0 <= yy < H and t[yy][xx] == TREE:
                    t[yy][xx] = GRASS

    villages = []
    for vi, v in enumerate(VILLAGES):
        villages.append(_village_sites(t, vi, v, rnd))
    return {"tiles": t, "villages": villages, "roads": roads}


def _road(t, a, b, rnd, wiggle=8):
    W, H = MAP_W, MAP_H
    (x0, y0), (x1, y1) = a, b
    mx = (x0 + x1) / 2 + rnd.uniform(-wiggle, wiggle)
    my = (y0 + y1) / 2 + rnd.uniform(-wiggle, wiggle)
    pts = []
    steps = int(math.hypot(x1 - x0, y1 - y0) * 1.6)
    for i in range(steps + 1):
        s = i / steps
        x = (1 - s) ** 2 * x0 + 2 * (1 - s) * s * mx + s * s * x1
        y = (1 - s) ** 2 * y0 + 2 * (1 - s) * s * my + s * s * y1
        pts.append((x, y))
        for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            xi, yi = int(x) + ox, int(y) + oy
            if 0 <= xi < W and 0 <= yi < H:
                t[yi][xi] = BRIDGE if t[yi][xi] in (WATER, DEEP, BRIDGE) else ROAD
    # pontos a cada ~2 tiles para animar caravanas
    out = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= 2:
            out.append(p)
    return [[round(x, 1), round(y, 1)] for x, y in out]


def _free(t, x, y, w, h, allow=(GRASS, GRASS2, FLOWER, TREE, SAND)):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            if not (0 <= xx < MAP_W and 0 <= yy < MAP_H) or t[yy][xx] not in allow:
                return False
    return True


def _clear(t, x, y, w, h, code=GRASS):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            if 0 <= xx < MAP_W and 0 <= yy < MAP_H and t[yy][xx] in (TREE, SAND):
                t[yy][xx] = code


def _village_sites(t, vi, v, rnd) -> dict:
    cx, cy = v["center"]
    kind = v["kind"]
    if kind == "aldeia":
        reserved = {(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)}
        plaza = (cx - 13, cy - 13, 27, 27)
    elif kind in ("castelo", "mosteiro"):
        reserved = {(i, j) for i in (-1, 0) for j in (-1, 0)}
        plaza = (cx - 13, cy - 13, 18, 18)
    else:
        reserved = {(0, 0)}
        plaza = (cx - 4, cy - 4, 9, 9)
    px, py, pw, ph = plaza
    for yy in range(py, py + ph):
        for xx in range(px, px + pw):
            if 0 <= xx < MAP_W and 0 <= yy < MAP_H and t[yy][xx] not in (WATER, DEEP, BRIDGE):
                t[yy][xx] = PLAZA
    cands = []
    R = 18
    for bi in range(-R, R + 1):
        for bj in range(-R, R + 1):
            if (bi, bj) in reserved:
                continue
            bx, by = cx - 4 + BLOCK * bi, cy - 4 + BLOCK * bj
            for ox, oy in ((0, 0), (4, 0), (0, 4), (4, 4)):
                x, y = bx + ox, by + oy
                if not _free(t, x, y, 4, 4):
                    continue
                d = math.hypot(x + 2 - cx, y + 2 - cy)
                cands.append((d + rnd.uniform(0, 4.5), x, y))
    cands.sort()
    plots = [[x, y] for _, x, y in cands[:v["plots"]]]
    for x, y in plots:
        _clear(t, x, y, 4, 4)
    # rio mais próximo (moinho / cais)
    best = None
    for y in range(cy - 30, cy + 31):
        for x in range(cx - 80, cx + 80):
            if 0 <= x < MAP_W and 0 <= y < MAP_H and t[y][x] == WATER:
                d = math.hypot(x - cx, y - cy)
                if best is None or d < best[0]:
                    best = (d, x, y)
    river = None
    if best:
        _, rx, ry = best
        side = 1 if rx < cx else -1
        x = rx
        while 0 <= x < MAP_W and t[ry][x] in (WATER, DEEP):
            x += side
        river = [x if side > 0 else x - 4, ry - 2, side]
    return {"center": [cx, cy], "plaza": list(plaza), "plots": plots, "street0": [cx - 4, cy - 4],
            "river": river}


def nearest_plot(plots, taken, tx, ty, ok=None):
    best, bi = None, -1
    for i, (x, y) in enumerate(plots):
        if i in taken or (ok and not ok(i)):
            continue
        d = math.hypot(x + 2 - tx, y + 2 - ty)
        if best is None or d < best:
            best, bi = d, i
    return bi


def encode_tiles(t) -> str:
    return "".join("".join(row) for row in t)
