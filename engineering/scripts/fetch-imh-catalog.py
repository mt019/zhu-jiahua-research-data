#!/usr/bin/env python3
"""抓近史所檔案館一個全宗的冊級目錄，寫成 data/derived/archive-usage/catalog-<全宗代號>.jsonl。

用法：
  python3 engineering/scripts/fetch-imh-catalog.py            # 全宗 301 朱家驊，已抓的頁跳過
  python3 engineering/scripts/fetch-imh-catalog.py --refresh  # 全部重抓（目錄有增補時）

原始結果頁存 data/raw/web/imh-catalog/<全宗代號>/page-NNN.html（不進版控），
解析結果與 meta 進版控。解析筆數與檢索系統報的「總共找到」不一致就 exit 1，不寫產物。
檢索系統的用法見 skill `archives-mh-sinica-search`。
"""
import argparse
import http.cookiejar
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://archivesonline.mh.sinica.edu.tw'
PAGE_SIZE = 100


def build_opener():
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [('User-Agent', 'Mozilla/5.0 (Macintosh) zhu-jiahua-research')]
    return op


def get(op, path, params, tries=4):
    url = BASE + path + ('?' + urllib.parse.urlencode(params) if params else '')
    for i in range(tries):
        try:
            with op.open(url, timeout=60) as r:
                return r.read().decode('utf-8')
        except Exception as e:  # 逾時與連線重設：退避重試，次數用盡才拋
            if i == tries - 1:
                raise
            print(f'  重試 {i + 1}：{e}', file=sys.stderr)
            time.sleep(5 * (i + 1))


def query_params(fond):
    return {'query_term': '', 'query_field': 'text', 'query_op': 'and',
            'filter_term': f'"{fond}"', 'filter_field': 'fond.raw',
            'filter_op': 'term', 'filter_bool': 'and'}


def site_total(html):
    m = re.search(r'總共找到(?:<[^>]+>|\s)*([\d,]+)', html)
    return int(m.group(1).replace(',', '')) if m else None


def parse_rows(html):
    """結果頁每一筆：detail 連結、冊名、館藏號、起訖日期、提供方式。"""
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', html, flags=re.S)
    parts = re.split(r'href="(/detail/[0-9a-f]{32}/\?seq=\d+)"', t)
    rows = []
    flat = [re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', x)) for x in parts]
    for i in range(1, len(parts), 2):
        body = flat[i + 1]
        # 每一筆的層級（冊、系列、副全宗、全宗）印在前一段的末尾，緊接序號：「…2357系列」
        lv = re.search(r'\d+(冊|系列|副全宗|全宗)(?:<a[^>]*)?$', flat[i - 1])
        level = lv.group(1) if lv else None
        if level and level != '冊':
            title = re.sub(r'^.*?>', '', body.split('全宗類別')[0])
            rows.append({'level': level, 'id': None, 'title': title,
                         'detail': parts[i].split('?')[0]})
            continue
        # 日期欄可缺（301-01-01-002〈任內重要工作設施〉這類冊沒有著錄日期）
        m = re.search(r'館藏號([0-9A-Za-z-]+)(?:日期(.*?))?全宗類別(.*?)提供方式/地點(.*?)(?:\d+(?:冊|系列|副全宗|全宗)|$)', body)
        if not m or level is None:
            rows.append(None)  # 留位置給呼叫端報「這一筆解析不了」
            continue
        title = body[:body.find('館藏號')]
        title = re.sub(r'^.*?>', '', title)
        start, _, end = (m.group(2) or '').partition('~')
        rows.append({
            'level': '冊',
            'id': m.group(1),
            'title': title,
            'dateStart': start,
            'dateEnd': end or start,
            'access': m.group(4).split('上一頁')[0],  # 每頁末筆後面接著翻頁列
            'detail': parts[i].split('?')[0],
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fond', default='301 朱家驊')
    ap.add_argument('--refresh', action='store_true')
    a = ap.parse_args()
    code = a.fond.split()[0]
    rawdir = ROOT / 'data/raw/web/imh-catalog' / code
    rawdir.mkdir(parents=True, exist_ok=True)
    outdir = ROOT / 'data/derived/archive-usage'
    outdir.mkdir(parents=True, exist_ok=True)

    op = build_opener()
    get(op, '/', None)
    first = get(op, '/search/', query_params(a.fond))
    total = site_total(first)
    if not total:
        sys.exit(f'檢索頁讀不到「總共找到」：全宗名「{a.fond}」可能不對，或 session 沒建起來')
    pages = -(-total // PAGE_SIZE)
    print(f'全宗 {a.fond}：檢索系統報 {total} 筆，{pages} 頁')

    rows = []
    for p in range(1, pages + 1):
        f = rawdir / f'page-{p:03d}.html'
        if a.refresh or not f.exists() or f.stat().st_size < 10000:
            # 檢索條件存在 session 裡；翻頁只帶 page 與 page_size，另帶查詢參數會被當成新查詢而永遠回第 1 頁
            html = get(op, '/refine-search/', {'page_size': PAGE_SIZE, 'form': 'normal', 'page': p})
            f.write_text(html)
            time.sleep(1.5)
        got = parse_rows(f.read_text())
        bad = sum(1 for r in got if r is None)
        if bad:
            sys.exit(f'第 {p} 頁有 {bad} 筆解析不了：頁面結構變了，改 parse_rows')
        vols = [r for r in got if r['level'] == '冊']
        print(f'  第 {p} 頁：{len(got)} 筆（冊 {len(vols)}），'
              f'{vols[0]["id"] if vols else "-"} 至 {vols[-1]["id"] if vols else "-"}')
        rows.extend(got)

    # 全宗、副全宗、系列這幾層的詳目頁也不印館藏號。改從每個系列碼的第一冊詳目頁讀
    # 「全宗／副全宗／系列」三個名稱，再按名稱對回這幾層，館藏號取該冊號的前一、二、三段
    lvdir = rawdir / 'levels'
    lvdir.mkdir(exist_ok=True)
    first_vol = {}
    for r in rows:
        if r['level'] == '冊':
            first_vol.setdefault('-'.join(r['id'].split('-')[:3]), r)
    names = {}
    for prefix, r in sorted(first_vol.items()):
        f = lvdir / (r['id'] + '.html')
        if a.refresh or not f.exists():
            f.write_text(get(op, r['detail'], None))
            time.sleep(1.0)
        t = re.sub(r'<[^>]+>', '|', re.sub(r'<script.*?</script>|<style.*?</style>', '', f.read_text(), flags=re.S))
        t = re.sub(r'\s+', '', t)
        t = t[t.find('館藏號||'):]  # 頁首導覽列也有「全宗」二字，只看欄位區
        got = {k: re.search(r'\|' + k + r'\|+([^|]+)\|', t) for k in ('全宗', '副全宗', '系列')}
        if not all(got.values()):
            sys.exit(f'{r["id"]} 的詳目頁讀不到全宗／副全宗／系列：{f}')
        names[('系列', got['系列'].group(1))] = prefix
        names[('副全宗', got['副全宗'].group(1))] = '-'.join(prefix.split('-')[:2])
        names[('全宗', got['全宗'].group(1))] = prefix.split('-')[0]
    for r in rows:
        if r['level'] == '冊':
            continue
        r['id'] = names.get((r['level'], r['title']))
        if not r['id']:
            sys.exit(f'{r["level"]}〈{r["title"]}〉對不到任何一冊的詳目頁所記名稱')
    series = {v: k[1] for k, v in names.items() if k[0] == '系列'}
    for r in rows:
        if r['level'] == '冊':
            r['series'] = series.get('-'.join(r['id'].split('-')[:3]), '')

    ids = [r['id'] for r in rows]
    dup = {i for i in ids if ids.count(i) > 1}
    if len(rows) != total or dup:
        sys.exit(f'解析 {len(rows)} 筆，系統報 {total} 筆；重複館藏號 {sorted(dup)[:5]}。'
                 f'產物未寫。先刪 {rawdir} 重抓，仍不符就是頁面結構變了，改 parse_rows')
    rows.sort(key=lambda r: [int(x) if x.isdigit() else x for x in r['id'].split('-')])
    with open(outdir / f'catalog-{code}.jsonl', 'w') as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + '\n')
    levels = {}
    for r in rows:
        levels[r['level']] = levels.get(r['level'], 0) + 1
    meta = {'fond': a.fond, 'siteTotal': total, 'parsed': len(rows), 'levels': levels,
            'fetchedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'source': BASE + '/search/'}
    (outdir / f'catalog-{code}.meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1) + '\n')
    print(f'寫入 catalog-{code}.jsonl：{len(rows)} 筆，各層 {levels}')


if __name__ == '__main__':
    main()
