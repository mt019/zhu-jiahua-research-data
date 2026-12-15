#!/usr/bin/env python3
"""字形核對圖：對年譜各頁每個候選字（為爲、教敎、強强、真眞、税稅、欸欵）的每一處，
用 GCV 逐字座標從原頁圖裁一小塊，排成核對圖，供人逐處判定原書排的是哪一形。

用法：glyph-sheet.py <輸出目錄> [PDF頁 ...]    省略頁碼＝預設 36 頁（2026-12 年譜字形核對批）
輸出：<輸出目錄>/sheet-NN.png 與 index.tsv（編號、頁、GCV 所讀字、上下文）。
"""
import json, sys, os
from PIL import Image, ImageDraw, ImageFont

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
CAND = set(os.environ.get('GLYPH_CAND', '為爲教敎強强真眞税稅欸欵'))
DEFAULT = [*range(1,11),*range(12,17),*range(18,23),*range(42,46),*range(48,52),54,55,57,58,*range(60,64)]
out = sys.argv[1]
pages = [int(x) for x in sys.argv[2:]] or DEFAULT
os.makedirs(out, exist_ok=True)
FONT = ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc', 15)
COLS, ROWS, TILE, LAB = 5, 4, 300, 36
items = []
for p in pages:
    d = json.load(open(f'{root}/data/materials/chronology/gcv/json/pg-{p:02d}.json'))
    syms = [s for pg in d['fullTextAnnotation']['pages'] for b in pg['blocks']
            for pa in b['paragraphs'] for w in pa['words'] for s in w['symbols']]
    img = Image.open(f'{root}/data/materials/chronology/pages/pg-{p:02d}.png').convert('RGB')
    for i, s in enumerate(syms):
        if s['text'] not in CAND: continue
        v = s['boundingBox']['vertices']
        xs = [q.get('x', 0) for q in v]; ys = [q.get('y', 0) for q in v]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        cx, cy, sz = (x0+x1)//2, (y0+y1)//2, max(x1-x0, y1-y0, 40)
        half = int(sz*1.8)
        crop = img.crop((cx-half, cy-half, cx+half, cy+half))
        sc = TILE/(2*half)
        crop = crop.resize((TILE, TILE), Image.LANCZOS)
        dr = ImageDraw.Draw(crop)
        dr.rectangle([(x0-cx+half)*sc-2, (y0-cy+half)*sc-2, (x1-cx+half)*sc+2, (y1-cy+half)*sc+2], outline=(220, 0, 0))
        ctx = ''.join(t['text'] for t in syms[max(0, i-3):i]) + '[' + s['text'] + ']' + ''.join(t['text'] for t in syms[i+1:i+4])
        items.append((p, s['text'], ctx, crop))
per = COLS*ROWS
with open(f'{out}/index.tsv', 'w') as f:
    for n, (p, c, ctx, _) in enumerate(items, 1):
        f.write(f'{n}\t{p}\t{c}\t{ctx}\n')
for k in range(0, len(items), per):
    sheet = Image.new('RGB', (COLS*TILE, ROWS*(TILE+LAB)), 'white')
    dr = ImageDraw.Draw(sheet)
    for j, (p, c, ctx, crop) in enumerate(items[k:k+per]):
        x, y = (j % COLS)*TILE, (j//COLS)*(TILE+LAB)
        sheet.paste(crop, (x, y+LAB))
        dr.text((x+4, y+2), f'#{k+j+1} p{p} GCV={c}', fill=(0, 0, 150), font=FONT)
        dr.text((x+4, y+18), ctx, fill=(0, 0, 0), font=FONT)
    sheet.save(f'{out}/sheet-{k//per+1:02d}.png')
print(len(items), 'crops,', (len(items)+per-1)//per, 'sheets')
