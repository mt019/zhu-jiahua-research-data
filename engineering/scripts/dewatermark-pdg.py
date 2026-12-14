#!/usr/bin/env python3
"""超星 Pdg2Pic 轉檔 PDF 的「PDG」石碑浮水印：像素層、確定性去除（不用任何生成式補圖）。

用法（需 pikepdf、numpy、pillow；本機環境在 ~/.cache/pdg-dewatermark/venv）：
  ~/.cache/pdg-dewatermark/venv/bin/python dewatermark-pdg.py [--vol 2] [--force]
  ~/.cache/pdg-dewatermark/venv/bin/python dewatermark-pdg.py --pdf X.pdf --out-dir clean

輸出：<out-dir>/<原檔名去 .pdf>.去水印.pdf、同名 .報表.csv、.遮罩.png。已有輸出的卷跳過（--force 重做）。
原檔只讀不寫。文字層與其他物件不動，只換影像串流。

實測（傅斯年遺札 2011，2026-12-14）：
- 第 2 卷 4-bit indexed（16 階灰，索引 i = 灰 17*i）頁：浮水印是固定形狀的石碑，貼右下角，
  與影像右下角的相對位置各頁相同（高度 1533–1588、寬 982–983 皆然，錨點取右下）。
  石碑本體是灰階索引 14（238），碑上篆字與 PDG 字樣是索引 15（紙白）；紙底也是 15。
  各頁各像素的中位數 <15 的集合即遮罩（52651 像素，框 520 列 x 383 欄，自右下角起算）。
- 去除規則：只改「遮罩內、索引恰為 WM_IDX（14）」的像素為紙白（15）。索引 <14（正文、印章、
  壓在碑上的字，含其筆畫邊緣）一律不動，所以暗像素數（灰 <100，即索引 <=5）前後必相等。
  門檻是從資料量的：遮罩內全樣本值分佈在 14 以上只有 14 與 15 兩階，其餘皆字跡。
- 每頁先在 ±2 像素內找最佳位移（遮罩內索引==14 的比例最高者）；比例 <0.4 視為該頁無浮水印
  （或被圖片蓋住），不改並在報表標 low_score，由人工看。
- 第 1、3 卷頁面影像是 1-bit（CCITT 黑白），沒有灰階可供浮水印存在，視為無浮水印、不輸出複本。
- RGB（JPEG／Flate）頁與嵌入的灰階 JPEG 圖（封面、封底、插圖）：浮水印與照片疊合，沒有確定性
  的像素層做法（JPEG 重新編碼會動到整頁），一律不動並在報表標 skipped。

驗收（逐頁，寫進報表；任一頁暗像素數不等就以非零碼結束並停止）：
  1. 重新打開「輸出檔」解碼，不用記憶體裡的結果。
  2. 暗像素數（索引<=5）前後相等。
  3. 框外像素逐一相等；框內被改的像素必為遮罩內且原值==WM_IDX、新值==15。
"""
import argparse, csv, io, os, sys, zlib
import numpy as np
import pikepdf
from PIL import Image

BOX_H, BOX_W = 520, 383     # 右下角框，涵蓋石碑遮罩（遮罩 bbox 實測 y 1134..1450 之類，自底算 <=520）
SHIFT = 2                   # 每頁位移搜尋範圍
DARK_MAX = 5                # 索引 <=5 即灰 <=85 ，< 100
WHITE = 15
MIN_SCORE = 0.4
SAMPLE_PAGES = 80           # 估遮罩用的頁數
SRC_DIR = os.path.expanduser(
    "~/Documents/NTU/1142/zhu-jiahua-research-data/data/raw/books/fu-sinian-yizha-2011")


def page_image(pdf, n):
    xo = pdf.pages[n].Resources.get('/XObject')
    if xo is None or len(xo) != 1:
        return None
    return list(xo.values())[0]


def is_gray4(im):
    """4-bit indexed、DeviceRGB 調色盤為灰階斜坡、Flate+PNG predictor。"""
    try:
        if str(im.get('/Filter')) != '/FlateDecode' or int(im.BitsPerComponent) != 4:
            return False
        cs = im.ColorSpace
        if str(cs[0]) != '/Indexed' or int(cs[2]) != 15:
            return False
        pal = bytes(cs[3].read_bytes()) if hasattr(cs[3], 'read_bytes') else bytes(cs[3])
        return all(pal[3*i] == pal[3*i+1] == pal[3*i+2] == 17*i for i in range(16))
    except Exception:
        return False


def decode_idx(im):
    w, h = int(im.Width), int(im.Height)
    rb = (w + 1) // 2
    b = np.frombuffer(im.read_bytes(), np.uint8)
    if b.size != rb * h:
        raise ValueError(f"unexpected size {b.size} vs {rb*h}")
    b = b.reshape(h, rb)
    a = np.empty((h, rb * 2), np.uint8)
    a[:, 0::2] = b >> 4
    a[:, 1::2] = b & 15
    return a[:, :w]


def encode_idx(a):
    h, w = a.shape
    if w % 2:
        a = np.concatenate([a, np.zeros((h, 1), np.uint8)], axis=1)
    packed = (a[:, 0::2] << 4) | a[:, 1::2]
    return packed.astype(np.uint8)


def png_predict(packed):
    """逐列從 None／Sub／Up 擇最小絕對和者，輸出 PNG predictor 資料（含每列濾鏡位元組）。"""
    h, rb = packed.shape
    p = packed.astype(np.int16)
    prev = np.vstack([np.zeros((1, rb), np.int16), p[:-1]])
    sub = p.copy(); sub[:, 1:] -= p[:, :-1]
    up = p - prev
    def cost(x):
        x = (x & 0xFF).astype(np.int16); x = np.where(x > 127, 256 - x, x)
        return x.sum(axis=1)
    costs = np.stack([cost(p), cost(sub), cost(up)])
    best = costs.argmin(axis=0)
    out = np.empty((h, rb + 1), np.uint8)
    for t, arr in enumerate((p, sub, up)):
        sel = best == t
        out[sel, 0] = t
        out[sel, 1:] = (arr[sel] & 0xFF).astype(np.uint8)
    return out.tobytes()


def box(a):
    return a[-BOX_H:, -BOX_W:]


def estimate_mask(pdf, pages):
    pick = pages[::max(1, len(pages) // SAMPLE_PAGES)][:SAMPLE_PAGES]
    stack = [box(decode_idx(page_image(pdf, n))) for n in pick]
    med = np.median(np.stack(stack), axis=0).astype(np.uint8)
    mask = med < WHITE
    vals = med[mask]
    wm = int(np.bincount(vals).argmax())
    return mask, wm, len(pick)


def find_shift(crop_pad, mask, wm):
    """crop_pad：右下角（BOX_H+2*SHIFT）x（BOX_W+2*SHIFT）含邊；回傳 (best_score, dy, dx)。"""
    best = (-1.0, 0, 0)
    n = mask.sum()
    for dy in range(-SHIFT, SHIFT + 1):
        for dx in range(-SHIFT, SHIFT + 1):
            y0 = SHIFT + dy; x0 = SHIFT + dx
            sub = crop_pad[y0:y0 + BOX_H, x0:x0 + BOX_W]
            s = float(((sub == wm) & mask).sum()) / n
            if s > best[0]:
                best = (s, dy, dx)
    return best


def shifted_mask(mask, dy, dx):
    """把遮罩位移 (dy,dx) 後回傳（框的座標系；超出者截掉）。"""
    m = np.zeros_like(mask)
    H, W = mask.shape
    ys = slice(max(0, dy), min(H, H + dy)); yd = slice(max(0, -dy), min(H, H - dy))
    xs = slice(max(0, dx), min(W, W + dx)); xd = slice(max(0, -dx), min(W, W - dx))
    m[ys, xs] = mask[yd, xd]
    return m


def padded_crop(a):
    h, w = a.shape
    y1 = h; y0 = h - BOX_H - SHIFT
    x1 = w; x0 = w - BOX_W - SHIFT
    # 底、右各缺 SHIFT 邊：補 15
    crop = np.full((BOX_H + 2 * SHIFT, BOX_W + 2 * SHIFT), WHITE, np.uint8)
    crop[:BOX_H + SHIFT, :BOX_W + SHIFT] = a[y0:y1, x0:x1]
    return crop


def process_volume(pdf_path, out_dir, force):
    base = os.path.basename(pdf_path)[:-4]
    out_pdf = os.path.join(out_dir, base + ".去水印.pdf")
    out_csv = os.path.join(out_dir, base + ".去水印.報表.csv")
    out_mask = os.path.join(out_dir, base + ".去水印.遮罩.png")
    if os.path.exists(out_pdf) and os.path.exists(out_csv) and not force:
        print(f"[skip] {base}: 已有輸出")
        return 0
    pdf = pikepdf.open(pdf_path)
    N = len(pdf.pages)
    kinds = []
    for n in range(N):
        im = page_image(pdf, n)
        kinds.append('noimg' if im is None else ('gray4' if is_gray4(im) else 'other'))
    g4 = [n for n in range(N) if kinds[n] == 'gray4']
    print(f"[{base}] pages={N} gray4={len(g4)} other={kinds.count('other')} noimg={kinds.count('noimg')}", flush=True)
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    if len(g4) < 10:
        for n in range(N):
            rows.append(dict(page=n + 1, kind=kinds[n], action='none', score='', dy='', dx='',
                             changed=0, dark_before='', dark_after='', outside_equal='', note='no gray levels; no watermark possible'))
        write_csv(out_csv, rows)
        print(f"[{base}] 無 4-bit 灰階頁，不產生複本；報表 {out_csv}")
        return 0
    mask, wm, ns = estimate_mask(pdf, g4)
    Image.fromarray((mask * 255).astype(np.uint8)).save(out_mask)
    print(f"[{base}] mask pixels={int(mask.sum())} wm_idx={wm} (gray {wm*17}) from {ns} pages", flush=True)
    for n in range(N):
        if kinds[n] != 'gray4':
            rows.append(dict(page=n + 1, kind=kinds[n], action='skipped', score='', dy='', dx='', changed=0,
                             dark_before='', dark_after='', outside_equal='', note='non gray4 image left untouched'))
            continue
        im = page_image(pdf, n)
        a = decode_idx(im)
        h, w = a.shape
        score, dy, dx = find_shift(padded_crop(a), mask, wm)
        if score < MIN_SCORE:
            rows.append(dict(page=n + 1, kind='gray4', action='low_score', score=f"{score:.3f}", dy=dy, dx=dx,
                             changed=0, dark_before='', dark_after='', outside_equal='', note='stamp not found; untouched'))
            continue
        # 位移 dy,dx：頁面上石碑相對遮罩的偏移，遮罩移到頁面座標
        m = shifted_mask(mask, dy, dx)
        b = a[-BOX_H:, -BOX_W:]
        sel = m & (b == wm)
        # 以框內座標改值
        a2 = a.copy()
        sub = a2[-BOX_H:, -BOX_W:]
        sub[sel] = WHITE
        im.write(zlib.compress(png_predict(encode_idx(a2)), 9), filter=pikepdf.Name.FlateDecode,
                 decode_parms=pikepdf.Dictionary(BitsPerComponent=4, Colors=1, Columns=w, Predictor=15))
        rows.append(dict(page=n + 1, kind='gray4', action='cleaned', score=f"{score:.3f}", dy=dy, dx=dx,
                         changed=int(sel.sum()), dark_before='', dark_after='', outside_equal='', note=''))
        if (n + 1) % 50 == 0:
            print(f"  {n+1}/{N}", flush=True)
    tmp = out_pdf + ".tmp"
    pdf.save(tmp, object_stream_mode=pikepdf.ObjectStreamMode.preserve, compress_streams=True)
    pdf.close()
    # ---- 驗收：重新打開輸出檔，與原檔逐頁比 ----
    orig = pikepdf.open(pdf_path); new = pikepdf.open(tmp)
    assert len(new.pages) == N
    bad = 0
    for r in rows:
        if r['action'] != 'cleaned':
            continue
        n = r['page'] - 1
        a = decode_idx(page_image(orig, n)); b = decode_idx(page_image(new, n))
        assert a.shape == b.shape
        r['dark_before'] = int((a <= DARK_MAX).sum()); r['dark_after'] = int((b <= DARK_MAX).sum())
        diff = a != b
        inbox = np.zeros(a.shape, bool); inbox[-BOX_H:, -BOX_W:] = True
        outside_ok = not diff[~inbox].any()
        ys, xs = np.where(diff)
        change_ok = bool(((a[diff] == wm) & (b[diff] == WHITE)).all())
        r['outside_equal'] = int(outside_ok and change_ok)
        if int(diff.sum()) != r['changed']:
            r['note'] += f" changed_mismatch({int(diff.sum())})"
        if r['dark_before'] != r['dark_after'] or not (outside_ok and change_ok):
            bad += 1
            print(f"[FAIL] page {r['page']}: dark {r['dark_before']}->{r['dark_after']} outside_ok={outside_ok} change_ok={change_ok}")
    write_csv(out_csv, rows)
    if bad:
        print(f"[{base}] 驗收失敗 {bad} 頁；暫存檔留在 {tmp}，報表 {out_csv}")
        return 1
    os.replace(tmp, out_pdf)
    ch = [r['changed'] for r in rows if r['action'] == 'cleaned']
    print(f"[{base}] OK cleaned={len(ch)} changed px min/median/max={min(ch)}/{int(np.median(ch))}/{max(ch)} -> {out_pdf}")
    return 0


def write_csv(path, rows):
    cols = ['page', 'kind', 'action', 'score', 'dy', 'dx', 'changed', 'dark_before', 'dark_after', 'outside_equal', 'note']
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--vol', type=int, nargs='*', default=[1, 2, 3])
    ap.add_argument('--pdf', nargs='*', help='直接指定 PDF，覆寫 --vol')
    ap.add_argument('--out-dir', default=os.path.join(SRC_DIR, 'clean'))
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()
    pdfs = args.pdf or [os.path.join(SRC_DIR, f"傅斯年遺札-第{v}卷-2011.pdf") for v in args.vol]
    rc = 0
    for p in pdfs:
        rc |= process_volume(p, args.out_dir, args.force)
    sys.exit(rc)


if __name__ == '__main__':
    main()
