#!/usr/bin/env python3
"""逐冊取近史所檔案館詳目頁的「舊檔號」，寫成 data/derived/archive-usage/old-ids-<全宗代號>.tsv。

全宗改編館藏號以前的研究用舊檔號引檔（黃麗安 2010 寫「《朱檔》函號 93-1」，即 301-01-06-331），
`build-archive-usage.py` 要靠這張對照才認得。舊檔號逐冊各自編，從館藏號推不出來，只能逐冊取。

用法（用系統的 /usr/bin/python3；Homebrew 的 3.14 驗證較嚴，拒收該站缺 Subject Key Identifier 的憑證）：
  /usr/bin/python3 engineering/scripts/fetch-imh-old-ids.py            # 全宗 301，已取的冊跳過
  /usr/bin/python3 engineering/scripts/fetch-imh-old-ids.py --limit 5  # 只取五冊，試跑用

讀 catalog-<代號>.jsonl 的冊與 detail 連結。原始詳目頁逐冊追加進
data/raw/web/imh-catalog/<代號>/details.jsonl.gz（一行一冊，含整頁 HTML；不進版控），
這個檔同時是續跑的進度：中斷後重跑只取還沒有的冊。全部取齊才寫 tsv；
有冊讀不到館藏號欄（頁面結構變了）就 exit 1，不寫產物。舊檔號欄空著的冊照實記空值並計數。
"""
import argparse
import fcntl
import gzip
import importlib.util
import json
import re
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('imh', Path(__file__).with_name('fetch-imh-catalog.py'))
imh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(imh)


def fields(html):
    """詳目頁欄位區的館藏號、冊、頁數、舊檔號。頁首導覽列也有「全宗」等字，只看「館藏號||」之後。"""
    t = re.sub(r'<[^>]+>', '|', re.sub(r'<script.*?</script>|<style.*?</style>', '', html, flags=re.S))
    t = re.sub(r'\s+', '', t)
    t = '|' + t[t.find('館藏號||'):]
    out = {}
    for k in ('館藏號', '冊', '頁數', '舊檔號'):
        m = re.search(r'\|' + k + r'\|+([^|]*)\|', t)
        out[k] = m.group(1) if m else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fond', default='301')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--delay', type=float, default=1.0)
    a = ap.parse_args()
    cat = ROOT / f'data/derived/archive-usage/catalog-{a.fond}.jsonl'
    vols = [r for r in map(json.loads, cat.open()) if r['level'] == '冊']
    raw = ROOT / f'data/raw/web/imh-catalog/{a.fond}/details.jsonl.gz'
    # 兩支同時追加同一個 .gz，兩段壓縮流交錯寫入，其後全部解不開（2026-10-25 查出 2,354 冊只剩 639 冊可讀）
    lock = open(raw.with_suffix('.lock'), 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f'另一支 fetch-imh-old-ids 正在寫 {raw.name}')
    done = {}
    if raw.exists():
        broken = False
        try:
            with gzip.open(raw, 'rt') as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except json.JSONDecodeError:  # 中斷時寫到一半的末行，丟掉重取
                        continue
                    done[r['id']] = r
        except (EOFError, OSError, zlib.error):
            # 行程被殺時最後一段壓縮流沒有收尾；中段損壞時 gzip 丟 zlib.error。
            # 不重寫的話，之後追加的資料接在壞段後面，下次也讀不到
            broken = True
        if broken:
            tmp = raw.with_suffix('.tmp')
            with gzip.open(tmp, 'wt') as fh:
                for r in done.values():
                    fh.write(json.dumps(r, ensure_ascii=False) + '\n')
            tmp.replace(raw)
            print(f'{raw.name} 尾端不完整，已用讀得到的 {len(done)} 冊重寫', flush=True)
    todo = [v for v in vols if v['id'] not in done]
    if a.limit:
        todo = todo[:a.limit]
    print(f'冊 {len(vols)}，已取 {len(done)}，本次取 {len(todo)}', flush=True)

    op = imh.build_opener()
    imh.get(op, '/', None)
    with gzip.open(raw, 'at') as fh:
        for n, v in enumerate(todo, 1):
            html = imh.get(op, v['detail'], None)
            f = fields(html)
            if f['館藏號'] != v['id']:
                sys.exit(f'{v["id"]} 的詳目頁讀到館藏號 {f["館藏號"]!r}：頁面結構變了或連結錯了，改 fields()')
            r = {'id': v['id'], 'detail': v['detail'], 'oldId': f['舊檔號'], 'pages': f['頁數'],
                 'fetchedAt': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'html': html}
            fh.write(json.dumps(r, ensure_ascii=False) + '\n')
            fh.flush()
            done[v['id']] = r
            if n % 50 == 0 or n == len(todo):
                print(f'  {n}/{len(todo)}：{v["id"]} 舊檔號 {f["舊檔號"]!r}', flush=True)
            time.sleep(a.delay)

    if len(done) < len(vols):
        print(f'尚缺 {len(vols) - len(done)} 冊，tsv 未寫；重跑即續取')
        return
    out = ROOT / f'data/derived/archive-usage/old-ids-{a.fond}.tsv'
    empty = 0
    with out.open('w') as fh:
        fh.write('id\toldId\tpages\n')
        for v in vols:
            r = done[v['id']]
            empty += not r['oldId']
            fh.write(f'{v["id"]}\t{r["oldId"] or ""}\t{r["pages"] or ""}\n')
    old = [done[v['id']]['oldId'] for v in vols if done[v['id']]['oldId']]
    dup = sorted({o for o in old if old.count(o) > 1})
    print(f'寫入 {out.name}：{len(vols)} 冊，舊檔號空白 {empty} 冊，重複的舊檔號 {len(dup)} 個 {dup[:5]}')


if __name__ == '__main__':
    main()
