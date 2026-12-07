#!/usr/bin/env python3
"""《傅斯年遺札》著重記號（字旁小圓圈「○」、實點「．」）的偵測原型。

方法：pdftoppm -cropbox 400 dpi 出頁圖 → 二值化 → 連通元件；取直徑約 0.9–1.5 mm 的空心環（圓圈）或實心點，
且同一列至少 3 個、列內間距近似等於字距者為候選；對到 vision/v*.boxes.tsv 的行框，以行框寬除字數估字位。
輸出 TSV（vol、pdf_page、line_y、字位起訖、行文、記號類型、位置、信心）。只印候選，不改任何資料檔。

用法：detect-fu-yizha-emphasis.py <卷> <起頁> [迄頁]  （環境：numpy、scipy、opencv-python-headless）
"""
import subprocess, sys, tempfile, pathlib
import cv2, numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOOK = ROOT / 'data/raw/books/fu-sinian-yizha-2011'
VIS = ROOT / 'data/materials/fu-sinian-yizha/vision'
DPI = 400


def render(vol, p, tmp):
    out = pathlib.Path(tmp) / f'v{vol}-{p}'
    subprocess.run(['pdftoppm', '-f', str(p), '-l', str(p), '-r', str(DPI), '-cropbox', '-png', '-singlefile',
                    str(BOOK / f'傅斯年遺札-第{vol}卷-2011.pdf'), str(out)], check=True)
    return cv2.imread(str(out) + '.png', 0)


def load_lines(vol, p):
    rows = []
    for l in (VIS / f'v{vol}.boxes.tsv').read_text(encoding='utf-8').splitlines()[1:]:
        f = l.split('\t')
        if int(f[0]) == p:
            rows.append(dict(x0=float(f[1]), y0=float(f[2]), x1=float(f[3]), y1=float(f[4]), t=f[5]))
    return rows


def marks(im):
    """回傳 [(cx, cy, kind)]；kind 為 ring（空心）或 dot（實心）。"""
    H, W = im.shape
    scale = DPI / 400
    bw = (im < 140).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(bw, connectivity=8)
    lo, hi = 0.8 * 10 * scale, 1.2 * 22 * scale
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if not (lo <= w <= hi and lo <= h <= hi) or not (0.75 <= w / h <= 1.33):
            continue
        fill = a / (w * h)
        if fill < 0.62 and fill > 0.2:   # 圓環：填滿率約 0.45–0.6
            sub = (lab[y:y + h, x:x + w] == i)
            c = sub[h // 2 - 1:h // 2 + 2, w // 2 - 1:w // 2 + 2]
            if not c.any():              # 中心為空
                out.append((cen[i][0], cen[i][1], 'ring', w))
        elif fill >= 0.62 and w <= 14:
            out.append((cen[i][0], cen[i][1], 'dot', w))
    return out


def group_rows(ms):
    """同列（cy 差 ≤4 px）、同型、≥3 個、間距中位數 40–90 px 者成列。"""
    res = []
    for kind in ('ring', 'dot'):
        pts = sorted([m for m in ms if m[2] == kind], key=lambda m: m[1])
        cur = []
        for m in pts + [None]:
            if m is not None and cur and abs(m[1] - np.median([c[1] for c in cur])) <= 4:
                cur.append(m)
                continue
            if len(cur) >= 3:
                cur.sort(key=lambda c: c[0])
                d = np.diff([c[0] for c in cur])
                # 以字距（約 50–75 px）切成連續段
                seg = [cur[0]]
                for k in range(1, len(cur)):
                    if d[k - 1] <= 90:
                        seg.append(cur[k])
                    else:
                        if len(seg) >= 3:
                            res.append((kind, seg))
                        seg = [cur[k]]
                if len(seg) >= 3:
                    res.append((kind, seg))
            cur = [m] if m is not None else []
    return res


def run(vol, p, tmp):
    im = render(vol, p, tmp)
    H, W = im.shape
    lines = load_lines(vol, p)
    outs = []
    for kind, seg in group_rows(marks(im)):
        cy = np.mean([c[1] for c in seg]) / H
        # 圓圈在字上方：落在行框上緣上下 0.012 內
        cand = [l for l in lines if l['y0'] - 0.012 <= cy <= l['y1'] and l['x0'] - 0.01 <= seg[0][0] / W <= l['x1'] + 0.01]
        if not cand:
            outs.append((vol, p, f'{cy:.4f}', '', '', '', kind, 'above', 'noline'))
            continue
        l = min(cand, key=lambda l: abs(cy - l['y0']))
        t = l['t']
        cell = (l['x1'] - l['x0']) * W / max(len(t), 1)
        idx = sorted({min(len(t) - 1, max(0, int((c[0] - l['x0'] * W) / cell))) for c in seg})
        conf = 'high' if idx[-1] - idx[0] + 1 == len(idx) else 'mid'
        outs.append((vol, p, f'{cy:.4f}', idx[0], idx[-1] + 1, t, kind, 'above', conf, len(seg)))
    return outs


if __name__ == '__main__':
    vol, a = int(sys.argv[1]), int(sys.argv[2])
    b = int(sys.argv[3]) if len(sys.argv) > 3 else a
    with tempfile.TemporaryDirectory() as tmp:
        for p in range(a, b + 1):
            for o in run(vol, p, tmp):
                print('\t'.join(map(str, o)))
