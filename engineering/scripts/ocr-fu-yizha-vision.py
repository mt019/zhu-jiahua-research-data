#!/usr/bin/python3
"""《傅斯年遺札》三卷逐頁以 macOS Vision 辨讀，連同行框，一卷一檔。

輸出 data/materials/fu-sinian-yizha/vision/v{1,2,3}.boxes.tsv（不進版控，本支可重產）：
  欄位 pdf_page x0 y0 x1 y1 text，座標以頁寬頁高為 1、原點左上。
  行高分得出正文（約 0.020）與頁尾腳註（約 0.016），題下註與函題靠 y 與行首字。

用法：
  /usr/bin/python3 engineering/scripts/ocr-fu-yizha-vision.py [--volumes 1,2,3] [--pages 445-449]
  /usr/bin/python3 engineering/scripts/ocr-fu-yizha-vision.py --volumes 1 --redo-empty   組裝後補讀零行頁

- 400 dpi 重新渲染（嵌圖只有 150 ppi，2026-12-06 以 #681 金標量：400 dpi 認錯率 0.45%，
  直接抽原圖 0.64%）。第 3 卷是對開掃描以 CropBox 切頁，一律加 -cropbox。
- 逐頁結果先寫 vision/.progress-v{N}.jsonl，重跑跳過已完成頁；整卷完成才組裝 .boxes.tsv 並刪進度檔。
- 每頁前查可用記憶體，低於 1 GB 停下（16 GB 機器，同時只跑一支重批次）。
- 辨讀稿只當第二份讀法：符號、羅馬數字、外文不可信，典藏號須與文字層兩票比對。
"""
import argparse, json, os, re, subprocess, sys, tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PDF = str(REPO / 'data/raw/books/fu-sinian-yizha-2011') + '/傅斯年遺札-第{}卷-2011.pdf'
OUT = REPO / 'data/materials/fu-sinian-yizha/vision'
TOOL = Path.home() / '.claude/skills/cjk-print-ocr/ocr_vision_boxes'


def free_gb():
    out = subprocess.run(['vm_stat'], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    size = int(re.search(r'page size of (\d+)', out).group(1))
    n = sum(int(m.group(2)) for m in re.finditer(r'^Pages (free|inactive|speculative|purgeable):\s+(\d+)\.', out, re.M))
    return n * size / 1024 ** 3


def npages(pdf):
    out = subprocess.run(['pdfinfo', str(pdf)], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
    return int(re.search(r'^Pages:\s+(\d+)', out, re.M).group(1))


def ocr_page(pdf, p, tmp):
    png = Path(tmp) / f'p{p}'
    subprocess.run(['pdftoppm', '-f', str(p), '-l', str(p), '-r', '400', '-cropbox', '-png', '-singlefile',
                    str(pdf), str(png)], check=True, stdin=subprocess.DEVNULL)
    r = subprocess.run([str(TOOL), str(png) + '.png'], capture_output=True, text=True, check=True,
                       stdin=subprocess.DEVNULL)
    rows = [l.split('\t', 4) for l in r.stdout.splitlines() if l.count('\t') >= 4]
    if not rows:   # 2026-12-06 第 1 卷 109、322-327 頁批次中讀空，單獨重跑讀得到：重試一次
        r = subprocess.run([str(TOOL), str(png) + '.png'], capture_output=True, text=True, check=True,
                           stdin=subprocess.DEVNULL)
        rows = [l.split('\t', 4) for l in r.stdout.splitlines() if l.count('\t') >= 4]
    os.unlink(str(png) + '.png')
    return rows


def redo_empty(v):
    """已組裝的卷：零行的頁重讀，有讀到就寫回。封面、封底等確無文字的頁照舊零行。"""
    pdf = PDF.format(v)
    f = OUT / f'v{v}.boxes.tsv'
    lines = f.read_text(encoding='utf-8').splitlines()
    have = {int(l.split('\t', 1)[0]) for l in lines[1:]}
    empty = [p for p in range(1, npages(pdf) + 1) if p not in have]
    got = {}
    with tempfile.TemporaryDirectory() as tmp:
        for p in empty:
            rows = ocr_page(pdf, p, tmp)
            if rows:
                got[p] = rows
    body = [l for l in lines[1:]]
    for p, rows in got.items():
        body += [f'{p}\t' + '\t'.join(r) for r in rows]
    body.sort(key=lambda l: int(l.split('\t', 1)[0]))   # 穩定排序，同頁行序不變
    f.write_text(lines[0] + '\n' + '\n'.join(body) + '\n', encoding='utf-8')
    print(f'v{v} 零行頁 {len(empty)}：補讀到 {sorted(got)}，仍零行 {sorted(set(empty) - set(got))}')


def run_volume(v, rng):
    pdf = PDF.format(v)
    total = npages(pdf)
    pages = range(rng[0], rng[1] + 1) if rng else range(1, total + 1)
    OUT.mkdir(parents=True, exist_ok=True)
    prog = OUT / f'.progress-v{v}.jsonl'
    done = {}
    if prog.exists():
        for l in prog.read_text(encoding='utf-8').splitlines():
            d = json.loads(l)
            done[d['p']] = d['rows']
    with tempfile.TemporaryDirectory() as tmp, prog.open('a', encoding='utf-8') as f:
        for p in pages:
            if p in done:
                continue
            if free_gb() < 1:
                sys.exit(f'可用記憶體低於 1 GB，停在第 {v} 卷 PDF {p} 頁；重跑會從此頁續')
            rows = ocr_page(pdf, p, tmp)
            f.write(json.dumps({'p': p, 'rows': rows}, ensure_ascii=False) + '\n')
            f.flush()
            done[p] = rows
            if p % 50 == 0:
                print(f'v{v} {p}/{total}', flush=True)
    if rng:
        print(f'v{v} 試跑 {rng[0]}-{rng[1]} 完成，進度檔保留，不組裝')
        return
    if any(p not in done for p in range(1, total + 1)):
        sys.exit(f'v{v} 尚有頁未完成')
    with (OUT / f'v{v}.boxes.tsv').open('w', encoding='utf-8') as f:
        f.write('pdf_page\tx0\ty0\tx1\ty1\ttext\n')
        for p in range(1, total + 1):
            for r in done[p]:
                f.write(f'{p}\t' + '\t'.join(r) + '\n')
    prog.unlink()
    print(f'v{v} 組裝完成：{total} 頁')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--volumes', default='1,2,3')
    ap.add_argument('--pages', help='試跑範圍，如 445-449；只寫進度檔')
    ap.add_argument('--redo-empty', action='store_true', help='已組裝的卷，零行的頁重讀')
    a = ap.parse_args()
    rng = tuple(int(x) for x in a.pages.split('-')) if a.pages else None
    if not TOOL.exists():
        sys.exit(f'缺 {TOOL}：cd 該目錄 swiftc -O ocr_vision_boxes.swift -o ocr_vision_boxes')
    for v in (int(x) for x in a.volumes.split(',')):
        redo_empty(v) if a.redo_empty else run_volume(v, rng)


if __name__ == '__main__':
    main()
