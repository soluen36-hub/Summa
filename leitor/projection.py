"""Perspectiva para as capas em 3D (sem Qt: a conta é testada aqui e o Qt só desenha os quadriláteros).

Convenção: o plano da tela é x (direita) e y (baixo); z cresce na direção de quem olha. A câmera fica a
`focal` pixels do plano z = 0, então um ponto com profundidade z aparece multiplicado por f / (f − z):
o que está mais perto parece maior. Quadriláteros vêm sempre na ordem TL, TR, BR, BL.
"""
from __future__ import annotations

import math

Point = tuple[float, float]
Quad = list[Point]


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _scale(z: float, focal: float) -> float:
    gap = focal - z
    return focal / gap if gap > focal * 0.05 else focal / (focal * 0.05)   # nunca atrás/na câmera


def project_point(x: float, y: float, z: float, cx: float, cy: float, focal: float) -> Point:
    s = _scale(z, focal)
    return cx + x * s, cy + y * s


def project_quad(cx: float, cy: float, w: float, h: float, yaw: float, focal: float, push: float = 0.0) -> Quad:
    """Retângulo w×h centrado em (cx, cy), girado `yaw` graus em torno do eixo vertical.

    yaw > 0 afasta a borda direita (e aproxima a esquerda). `push` empurra a capa inteira para trás (px).
    """
    a = math.radians(yaw)
    cos_a, sin_a = math.cos(a), math.sin(a)
    out: Quad = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = sx * w / 2, sy * h / 2
        out.append(project_point(x * cos_a, y, -x * sin_a - push, cx, cy, focal))
    return out


def box_faces(cx: float, base_y: float, thickness: float, width: float, height: float, yaw: float,
              focal: float, forward: float = 0.0) -> dict[str, Quad | None]:
    """Livro em pé (caixa) visto de frente, girado `yaw` graus em torno do eixo vertical da lombada.

    Com yaw = 0 só se vê a lombada, que fica no plano da prateleira (z = 0) e aparece exatamente como um
    retângulo `thickness` × `height`. Girando, o livro "abre" como uma porta: a capa (largura `width`, que
    ficava para dentro da prateleira) vem para a frente ao lado da lombada. A 90° só se vê a capa.
    `base_y` é a altura do chão (o livro cresce para cima); `forward` o traz para perto da câmera (px).
    Cada face é None quando está de costas.
    """
    a = math.radians(yaw)
    cos_a, sin_a = math.cos(a), math.sin(a)
    half_t = thickness / 2

    def face(corners) -> Quad:
        pts = []
        for x, y, z in corners:                       # gira em torno de y: normal (1,0,0) → (cos, 0, sin)
            pts.append(project_point(x * cos_a - z * sin_a, y, x * sin_a + z * cos_a + forward, cx, base_y, focal))
        return pts

    top, bottom = -height, 0.0
    spine = face([(-half_t, top, 0), (half_t, top, 0), (half_t, bottom, 0), (-half_t, bottom, 0)])
    cover = face([(half_t, top, 0), (half_t, top, -width), (half_t, bottom, -width), (half_t, bottom, 0)])
    # a normal da lombada é (-sin, 0, cos) e a da capa é (cos, 0, sin): só aparece a que olha para a câmera
    return {"spine": spine if cos_a > 1e-6 else None, "cover": cover if sin_a > 1e-6 else None}


def quad_bounds(quad: Quad) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in quad], [p[1] for p in quad]
    return min(xs), min(ys), max(xs), max(ys)


def point_in_quad(x: float, y: float, quad: Quad) -> bool:
    """O ponto está dentro do quadrilátero convexo (qualquer sentido de giro)?"""
    sign = 0
    for i in range(4):
        x1, y1 = quad[i]
        x2, y2 = quad[(i + 1) % 4]
        cross = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if abs(cross) < 1e-9:
            continue
        s = 1 if cross > 0 else -1
        if sign and s != sign:
            return False
        sign = s
    return True


def quad_area(quad: Quad) -> float:
    total = 0.0
    for i in range(4):
        x1, y1 = quad[i]
        x2, y2 = quad[(i + 1) % 4]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2


def perspective_coeffs(dst: Quad, src: Quad) -> list[float]:
    """Coeficientes (a..h) do PIL para desenhar `src` dentro de `dst` (só usado na prévia e nos testes).

    O PIL pede, para cada pixel de saída (x, y), o pixel de origem: u = (ax+by+c)/(gx+hy+1), v = (dx+ey+f)/(gx+hy+1).
    """
    rows, rhs = [], []
    for (x, y), (u, v) in zip(dst, src):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        rhs.append(u)
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs.append(v)
    n = 8
    for col in range(n):                                   # eliminação de Gauss com pivô parcial
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < 1e-12:
            raise ValueError("quadrilátero degenerado")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        rhs[col], rhs[pivot] = rhs[pivot], rhs[col]
        for r in range(n):
            if r != col:
                f = rows[r][col] / rows[col][col]
                if f:
                    rows[r] = [a - f * b for a, b in zip(rows[r], rows[col])]
                    rhs[r] -= f * rhs[col]
    return [rhs[i] / rows[i][i] for i in range(n)]


def qt_matrix(src: Quad, dst: Quad) -> tuple[float, ...]:
    """Os 9 números do QTransform(m11, m12, m13, m21, m22, m23, m31, m32, m33) que levam `src` em `dst`.

    O Qt usa x' = (m11·x + m21·y + m31) / (m13·x + m23·y + m33) e y' = (m12·x + m22·y + m32) / (mesmo divisor).
    """
    a, b, c, d, e, f, g, h = perspective_coeffs(src, dst)
    return a, d, g, b, e, h, c, f, 1.0


def apply_qt_matrix(m: tuple[float, ...], x: float, y: float) -> Point:
    """Aplica a matriz de `qt_matrix` a um ponto (usado nos testes)."""
    m11, m12, m13, m21, m22, m23, m31, m32, m33 = m
    den = m13 * x + m23 * y + m33
    return (m11 * x + m21 * y + m31) / den, (m12 * x + m22 * y + m32) / den
