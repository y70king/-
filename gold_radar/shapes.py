"""أشكال الشارت: قمتين، رأس وكتفين، مثلثات، أعلام، هارمونيك، إليوت، وايكوف... من قمم وقيعان مؤكدة بس (بدون إعادة رسم).
كل شكل ينكتب بنسخة الشراء، والبيع نفس الكود على السعر مقلوب."""
import numpy as np
import pandas as pd

import factors as F

try:
    from numba import njit
except ImportError:  # بالرادار الحي نافذة صغيرة، فبايثون العادي يكفي
    def njit(**_):
        return lambda f: f

NAMES = ["قاعين", "ثلاث قيعان", "رأس وكتفين مقلوب", "مثلث صاعد", "مثلث متماثل", "وتد هابط", "مستطيل", "علم", "ميكافون",
         "كوب وعروة", "نموذج 1-2-3", "كوازيمودو", "Gartley", "Bat", "Butterfly", "Crab", "Cypher", "Shark", "ABCD", "ثلاث دفعات",
         "وولف", "إليوت موجة 3", "إليوت موجة 5", "فيبو 61.8", "كسر ترند لاين", "قمم وقيعان صاعدة", "انكماش VCP", "ماسة", "راية"]


@njit(cache=True)
def _scan(h, l, c, a, k, draw):
    """قمم وقيعان زگزاگ (انعكاس k×ATR يأكدها)، وبعدها كل الأشكال. يرجع الستوب والهدف لكل شكل (NaN = ماكو إشارة)، ونقاط الرسم."""
    n, P = len(c), 29
    Z = np.zeros((n if draw else 1, 14))
    S = np.full((n, P), np.nan, np.float32); G = S.copy(); used = np.full(P, -1)
    X = np.zeros(9, np.int64); V = np.zeros(9); cnt = 0; up = True; ex, xi = h[0], 0
    r = lambda x, lo, hi: lo <= x <= hi
    for i in range(1, n):
        if not a[i] > 0: ex, xi = c[i], i; continue
        new = False
        if up:
            if h[i] >= ex: ex, xi = h[i], i
            elif ex - l[i] > k * a[i]: new = True
        else:
            if l[i] <= ex: ex, xi = l[i], i
            elif h[i] - ex > k * a[i]: new = True
        if new:
            X[1:] = X[:-1].copy(); V[1:] = V[:-1].copy(); X[0], V[0] = xi, ex; cnt += 1
            up = not up; xi = i; ex = h[i] if up else l[i]
        if cnt < 8 or i - X[0] > 80: continue
        A = a[i]
        if not up:  # آخر مؤكد قمة: كوازيمودو (قاع أعمق ثم قمة أعلى، والدخول بالرجوع للكتف)
            H1, L2, H3, L4 = V[0], V[1], V[2], V[3]
            if L2 < L4 and H1 > H3 and used[11] != X[0] and l[i] <= L4 and c[i] > L4 and L4 - L2 < 6 * A:
                used[11] = X[0]; S[i, 11] = L2 - .25 * A; G[i, 11] = H1
                if draw: Z[i, :7] = X[:7]; Z[i, 7:] = V[:7]
            continue
        L0, H1, L2, H3, L4, H5, L6 = V[0], V[1], V[2], V[3], V[4], V[5], V[6]
        x0, x1, x2, x3, x4, x5 = X[0], X[1], X[2], X[3], X[4], X[5]
        stop = L0 - .25 * A
        w1, w3, w5 = H1 - L2, H3 - L4, H5 - L6
        top = max(H1, H3); low = min(L0, L2)
        su = (H1 - H3) / (x1 - x3); sl = (L0 - L2) / (x0 - x2)
        line, lp = H1 + su * (i - x1), H1 + su * (i - 1 - x1)
        bH = c[i] > H1 and c[i - 1] <= H1
        bT = c[i] > top and c[i - 1] <= top
        bL = c[i] > line and c[i - 1] <= lp and i > x1
        def_ = -1
        for p in range(P):
            ok = False; t = 0.0; s = stop
            if p == 0: ok = bH and abs(L0 - L2) < .2 * (H1 - low) and H3 > H1 + .5 * (H1 - low); t = H1 + H1 - low; s = low - .25 * A
            elif p == 1: ok = bT and max(L0, L2, L4) - min(L0, L2, L4) < .25 * (top - min(low, L4)); t = 2 * top - min(low, L4); s = min(low, L4) - .25 * A
            elif p == 2:
                hd = (H1 + H3) / 2 - L2
                ok = bL and L2 < L0 - .15 * hd and L2 < L4 - .15 * hd and abs(L0 - L4) < .4 * hd and abs(H1 - H3) < .4 * hd; t = line + hd
            elif p == 3: ok = bT and abs(H1 - H3) < .15 * (top - L2) and L0 > L2 + .15 * (top - L2); t = top + top - L2
            elif p == 4: ok = bL and H1 < H3 - .1 * w3 and L0 > L2 + .1 * w1; t = line + H3 - L2
            elif p == 5: ok = bL and su < 0 and sl < 0 and su < 1.3 * sl; t = H3
            elif p == 6: ok = bT and abs(H1 - H3) < .15 * (top - low) and abs(L0 - L2) < .15 * (top - low); t = top + top - low
            elif p == 7: ok = bH and w1 > 4 * A and w1 / max(1, x1 - x2) > .25 * A and r((H1 - L0) / w1, .15, .5) and i - x1 < 2.5 * (x1 - x2); t = L0 + w1
            elif p == 8: ok = bH and H1 > H3 and L0 < L2 and L2 < L4; t = H1 + (H1 - L0) * .6
            elif p == 9: ok = bT and abs(H1 - H3) < .2 * (top - L2) and x1 - x3 > 25 and H1 - L0 < .45 * (H1 - L2) and i - x1 < x1 - x3; t = top + top - L2
            elif p == 10: ok = bH and L2 < L4 and L0 > L2 and H3 > H1; t = H1 + w1
            elif 12 <= p <= 20 or p == 23 or p == 25:
                if not new: continue
                XA, AB, BC, CD = H3 - L4, H3 - L2, H1 - L2, H1 - L0
                b_, cb, dx = AB / XA, BC / AB, (H3 - L0) / XA
                t = L0 + .618 * (max(H1, H3) - L0)
                if p == 12: ok = r(b_, .55, .69) and r(cb, .35, .92) and r(dx, .72, .85)
                elif p == 13: ok = r(b_, .35, .53) and r(cb, .35, .92) and r(dx, .84, .94)
                elif p == 14: ok = r(b_, .72, .85) and r(cb, .35, .92) and r(dx, 1.18, 1.45)
                elif p == 15: ok = r(b_, .35, .65) and r(cb, .35, .92) and r(dx, 1.5, 1.75)
                elif p == 16: ok = r(b_, .35, .65) and r((H1 - L4) / XA, 1.22, 1.45) and r((H1 - L0) / (H1 - L4), .72, .85)
                elif p == 17: ok = r(cb, 1.1, 1.65) and r((H1 - L0) / (H1 - L4), .86, 1.15)
                elif p == 18: ok = r(cb, .45, .82) and r(CD / AB, .88, 1.13)
                elif p == 19: ok = L4 > L2 and L2 > L0 and H3 > H1 and r((H3 - L2) / w3, 1.1, 1.75) and r((H1 - L0) / w1, 1.1, 1.75)
                elif p == 20: ok = L2 < L4 and H1 < H3 and H1 > L4 and L0 < L2 + (L2 - L4) / (x2 - x4) * (x0 - x2); t = H1
                elif p == 23: ok = H1 > H3 and L2 > L4 and r((H1 - L0) / w1, .5, .8); t = H1 + .27 * w1
                elif p == 25: ok = L0 > L2 and L2 > L4 and H1 > H3; t = H1 + (H1 - L0) * .5
            elif p == 21: ok = bH and w1 > 4 * A and L0 > L2 and r((H1 - L0) / w1, .382, .8) and L2 <= L4; t = L0 + 1.618 * w1
            elif p == 22: ok = bH and L4 < L2 and L2 < L0 and H1 > H3 and w1 > w3 and L0 > H3; t = L0 + w3
            elif p == 24: ok = bL and su < 0 and H5 > H3; t = H3
            elif p == 26: ok = bT and w5 > 1.25 * w3 and H3 - L2 > 1.25 * (H1 - L0) and L0 > L2 and L2 > L4; t = top + H3 - L2
            elif p == 27: ok = bL and H3 > H5 and L4 > L2 and H1 < H3 and L0 > L2; t = line + H3 - L2
            elif p == 28: ok = bL and H3 - L4 > 4 * A and H1 < H3 and L0 > L2 and H3 - L2 < .5 * w3; t = L0 + w3
            if ok and used[p] != x1 and c[i] - s < 8 * A and t > c[i]:
                used[p] = x1; S[i, p] = s; G[i, p] = t
                if draw: Z[i, :7] = X[:7]; Z[i, 7:] = V[:7]
    return S, G, Z


def shapes(b, ks=(2., 4.)):
    """اسم الشكل → (الإشارة، مسافة الستوب، مسافة الهدف)."""
    h, l, c, a = (x.to_numpy() for x in (b.high, b.low, b.close, F.atr(b)))
    out = {}
    for k in ks:
        U, D = _scan(h, l, c, a, k, False), _scan(-l, -h, -c, a, k, False)
        for p, nm in enumerate(NAMES):
            u, d = ~np.isnan(U[0][:, p]), ~np.isnan(D[0][:, p])
            s = np.where(u & ~d, 1, np.where(d & ~u, -1, 0))
            st = np.where(s > 0, c - U[0][:, p], -c - D[0][:, p]); tg = np.where(s > 0, U[1][:, p] - c, D[1][:, p] + c)
            out[f"{nm} ({'صغير' if k < 3 else 'كبير'})"] = (pd.Series(s, b.index), np.maximum(np.nan_to_num(st), .5 * a), np.nan_to_num(tg))
    return out


# كم نقطة من آخر القمم والقيعان ترسم الشكل
POINTS = dict(zip(NAMES, (4, 6, 6, 4, 4, 4, 4, 3, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5, 4, 6, 5, 3, 5, 3, 4, 4, 6, 6, 4)))
SELL = {"قاعين": "قمتين", "ثلاث قيعان": "ثلاث قمم", "رأس وكتفين مقلوب": "رأس وكتفين", "مثلث صاعد": "مثلث نازل", "وتد هابط": "وتد صاعد", "كوب وعروة": "كوب وعروة مقلوب", "قمم وقيعان صاعدة": "قمم وقيعان نازلة"}


def recent(b, bars, ks=(2., 4.)):
    """الأشكال اللي اكتملت بآخر كم شمعة وبعدها لا خربت ولا وصلت هدفها، ويه نقاطها وخط السعر للرسم. الأحدث أول."""
    h, l, c, a, t = *(x.to_numpy() for x in (b.high, b.low, b.close, F.atr(b))), b.index.as_unit("s").asi8
    out, n, scan = [], len(b), getattr(_scan, "py_func", _scan)
    for k in ks:
        for d, (S, G, Z) in ((1, scan(h, l, c, a, k, True)), (-1, scan(-l, -h, -c, a, k, True))):
            for i, p in zip(*np.nonzero(~np.isnan(S[n - bars:]))):
                i += n - bars
                s, g = d * float(S[i, p]), d * float(G[i, p])
                if (min(d * v for v in (l if d > 0 else h)[i + 1:]) <= d * s or max(d * v for v in (h if d > 0 else l)[i + 1:]) >= d * g) if i + 1 < n else False:
                    continue
                m = POINTS[NAMES[p]]
                a0 = int(Z[i, m - 1])
                idx = list(range(a0, n, max(1, (n - a0) // 60)))
                pts = [[int(t[int(Z[i, q])]), round(float(d * Z[i, 7 + q]), 1)] for q in range(m)][::-1]
                out.append(dict(name=NAMES[p] if d > 0 else SELL.get(NAMES[p], NAMES[p]), d=d, big=k > 3, t=int(t[i]), at=round(float(c[i]), 1),
                                stop=round(s, 1), goal=round(g, 1), pts=pts + [[int(t[i]), round(float(c[i]), 1)]],
                                line=[[int(t[q]), round(float(c[q]), 1)] for q in idx + [n - 1]]))
    return sorted(out, key=lambda q: (-q["t"], -q["big"]))
