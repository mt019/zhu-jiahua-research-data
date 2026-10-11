#!/usr/bin/env python3
"""朱家驊檔的引用統計：哪些冊、哪些件已見於已刊文獻。

輸入（都在 data/derived/archive-usage/）：
  catalog-301.jsonl      全宗冊目錄，fetch-imh-catalog.py 產生
  citing-works.json      引用文獻登記：每篇一筆，指向本機全文 .txt
  citations-manual.tsv   注裡不寫館藏號的引用，人工登記（司開國那一型）
  unmatched-ids.tsv      引用了而目錄裡沒有的館藏號，逐筆寫理由

輸出：
  citations.jsonl        逐筆引用（文獻、館藏號、冊名、件名、日期、出處片段）
  usage-301.csv          每冊一列：被幾篇文獻引、引了幾件
  summary.json           計數

用法：
  python3 engineering/scripts/build-archive-usage.py          # 重建產物
  python3 engineering/scripts/build-archive-usage.py --check  # 不寫檔，產物過期或任何一項不符就 exit 1

判準與限度見 docs/archive-usage.md。
"""
import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / 'data/derived/archive-usage'
FOND = '301'
ID_RE = re.compile(r'301-0\d-\d{2}-\d{3,4}')
# 形似本全宗館藏號的字串；與 ID_RE 不重疊而又出現者，多半是原刊漏印一段（龐桂芬 2009 圖 3 印成 301-07-001-132）
LOOSE_RE = re.compile(r'301-\d{1,2}-\d[\d-]*')
MIN_TEXT = 500  # 去空白後少於此數視為沒有全文
FW = str.maketrans('０１２３４５６７８９－：()', '0123456789-:（）')


def norm(text):
    return re.sub(r'\s+', '', text.translate(FW))


def load_catalog():
    f = D / f'catalog-{FOND}.jsonl'
    rows = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    meta = json.loads((D / f'catalog-{FOND}.meta.json').read_text())
    return rows, meta


def read_tsv(name):
    f = D / name
    if not f.exists():
        return []
    lines = [x for x in f.read_text().splitlines() if x.strip() and not x.startswith('#')]
    return list(csv.DictReader(io.StringIO('\n'.join(lines)), delimiter='\t'))


def extract(work_id, text):
    """從注與徵引書目抽出館藏號，連同它前面的冊名與件名。

    寫法例：見「徐悲鴻致朱騮先函」（1948年12月5日）、「復徐院長」（1948年12月21日），
    〈戰時應變〉，《朱家驊檔案》，檔號301-01-09-276。
    同一館藏號前面接幾個「件」就記幾筆；只有館藏號而抽不到件名的記一筆件名空白。
    """
    t = norm(text)
    out = []
    prev = 0
    for m in ID_RE.finditer(t):
        win = t[max(prev, m.start() - 400):m.start()]
        prev = m.end()
        vol = re.findall(r'〈([^〈〉]{1,40})〉', win)
        vol = vol[-1] if vol else ''
        # 件名只取最後一個分隔點（；。見）之後、冊名之前的那一段
        head = win[:win.rfind('〈')] if '〈' in win else win
        cut = max(head.rfind(x) for x in ('；', '。', '見', '藏', '⑴', '①', '②', '③', '④', '⑤', '⑥', '⑦', '⑧', '⑨'))
        seg = head[cut + 1:]
        items = re.findall(r'「([^「」]{1,80})」(?:（([^（）]{1,30})）)?', seg)
        if not items:
            # 中國大陸刊物用書名號標件名：《朱家骅致陈诚》（1937年12月4日），朱家骅档案，301-01-02-018
            items = [(n, d) for n, d in re.findall(r'《([^《》]{1,80})》(?:\(|（)([^（）()]{1,30})(?:\)|）)', seg)
                     if '檔案' not in n and '档案' not in n]
        snippet = t[max(0, m.start() - 60):m.end()]
        if not items:
            items = [('', '')]
        for name, date in items:
            out.append({'work': work_id, 'id': m.group(0), 'volume': vol,
                        'item': name, 'date': date, 'how': 'auto', 'snippet': snippet})
    return out


def malformed(text):
    """全文裡形似館藏號而 ID_RE 認不得的字串。正則對不上會靜默略過，所以另外列出來。"""
    t = norm(text)
    spans = [m.span() for m in ID_RE.finditer(t)]
    out = []
    for m in LOOSE_RE.finditer(t):
        if not any(a <= m.start() < b for a, b in spans):
            out.append(m.group(0).rstrip('-'))
    return out


def dedupe(cites):
    seen, out = set(), []
    for c in cites:
        k = (c['work'], c['id'], c['item'], c['date'])
        if k in seen:
            continue
        seen.add(k)
        out.append(c)
    # 同一篇同一冊既有具名件又有空白件時，空白那筆是徵引書目只列冊的重複
    named = {(c['work'], c['id']) for c in out if c['item']}
    return [c for c in out if c['item'] or (c['work'], c['id']) not in named]


def build():
    problems = []
    catalog, meta = load_catalog()
    catalog = [r for r in catalog if r['level'] == '冊']
    if meta.get('parsed') != meta.get('siteTotal') or not catalog:
        problems.append(f'目錄 {len(catalog)} 冊，meta 記 parsed={meta.get("parsed")} siteTotal={meta.get("siteTotal")}')
    if len(catalog) != meta.get('levels', {}).get('冊'):
        problems.append(f'catalog-{FOND}.jsonl 有 {len(catalog)} 冊，meta 記 {meta.get("levels")}')
    cat = {r['id']: r for r in catalog}

    works = json.loads((D / 'citing-works.json').read_text())['works']
    manual = read_tsv('citations-manual.tsv')
    manual_works = {r['work'] for r in manual}
    cites = []
    seen_works = 0
    for w in works:
        p = ROOT / w['text']
        if not p.exists():
            problems.append(f'{w["id"]}：全文檔不存在 {w["text"]}')
            continue
        text = p.read_text(errors='replace')
        if len(norm(text)) < MIN_TEXT:
            problems.append(f'{w["id"]}：全文去空白只有 {len(norm(text))} 字，視為沒有全文')
            continue
        seen_works += 1
        got = extract(w['id'], text)
        if not got and w['id'] not in manual_works and not w.get('noIdReason'):
            problems.append(f'{w["id"]}：抽不到任何館藏號，也沒有人工登記或 noIdReason')
        if got and w.get('noIdReason'):
            problems.append(f'{w["id"]}：登記為不寫館藏號（{w["noIdReason"]}），實際抽到 {len(got)} 筆，撤掉 noIdReason')
        cites.extend(got)
        for tok in malformed(text):
            if not any(r['work'] == w['id'] and tok in r.get('note', '') for r in manual):
                problems.append(f'{w["id"]}：「{tok}」形似館藏號而不合格式，回原文判定所指的冊，'
                                f'登記進 citations-manual.tsv 並在 note 寫入原印號碼')
    known = {w['id'] for w in works}
    for r in manual:
        if r['work'] not in known:
            problems.append(f'citations-manual.tsv：文獻 {r["work"]} 不在 citing-works.json')
        cites.append({'work': r['work'], 'id': r.get('id', ''), 'volume': r.get('volume', ''),
                      'item': r.get('item', ''), 'date': r.get('date', ''), 'how': 'manual',
                      'snippet': r.get('note', '')})
    cites = dedupe(cites)
    if seen_works == 0 or not catalog:
        problems.append(f'看到 {seen_works} 篇文獻、{len(catalog)} 冊目錄：至少要各有一個，否則這支統計什麼都沒看')

    exc_rows = read_tsv('unmatched-ids.tsv')
    exc = {r['id']: r['reason'] for r in exc_rows}
    # 原注誤植而查得到正確號碼的，統計時改記到正確的冊，引用紀錄保留原號
    fix = {r['id']: r['correctedTo'] for r in exc_rows if r.get('correctedTo')}
    for c in cites:
        if c['id'] in fix:
            c['printedId'], c['id'] = c['id'], fix[c['id']]
    for i, j in fix.items():
        if j not in cat:
            problems.append(f'unmatched-ids.tsv：{i} 改記的 {j} 不在目錄')
    cited_ids = {c.get('printedId', c['id']) for c in cites if c['id']}
    for i in sorted(i for i in cited_ids - set(cat) if i not in fix):
        if i not in exc:
            problems.append(f'館藏號 {i} 被引用而目錄沒有：查原注是否誤植，寫進 unmatched-ids.tsv 並附理由')
    for i in sorted(exc):
        if i in cat:
            problems.append(f'unmatched-ids.tsv 的 {i} 現在目錄裡有了，撤掉這一列')
        elif i not in cited_ids:
            problems.append(f'unmatched-ids.tsv 的 {i} 已沒有文獻引用，撤掉這一列')

    by_id = {}
    for c in cites:
        if c['id']:
            by_id.setdefault(c['id'], []).append(c)
    buf = io.StringIO()
    wr = csv.writer(buf, lineterminator='\n')
    wr.writerow(['id', 'series', 'title', 'dateStart', 'dateEnd', 'citingWorks', 'citedItems', 'works'])
    for r in catalog:
        cs = by_id.get(r['id'], [])
        ws = sorted({c['work'] for c in cs})
        wr.writerow([r['id'], r['series'], r['title'], r['dateStart'], r['dateEnd'], len(ws),
                     len({(c['item'], c['date']) for c in cs if c['item']}), ';'.join(ws)])
    cited_vols = sum(1 for r in catalog if r['id'] in by_id)
    summary = {'fond': meta.get('fond'), 'catalogFetchedAt': meta.get('fetchedAt'),
               'volumes': len(catalog), 'citedVolumes': cited_vols,
               'uncitedVolumes': len(catalog) - cited_vols,
               'works': len(works), 'worksRead': seen_works,
               'citations': len(cites), 'citationsWithoutId': sum(1 for c in cites if not c['id'])}
    jl = ''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in cites)
    return problems, {'citations.jsonl': jl, f'usage-{FOND}.csv': buf.getvalue(),
                      'summary.json': json.dumps(summary, ensure_ascii=False, indent=1) + '\n'}, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    problems, outputs, s = build()
    print(f'朱家驊檔引用統計：目錄 {s["volumes"]} 冊，讀了 {s["worksRead"]}/{s["works"]} 篇文獻，'
          f'{s["citations"]} 筆引用，見引 {s["citedVolumes"]} 冊')
    if a.check:
        for name, content in outputs.items():
            f = D / name
            if not f.exists() or f.read_text() != content:
                problems.append(f'{name} 過期：跑 python3 engineering/scripts/build-archive-usage.py 重建')
    else:
        if problems:
            print('\n'.join('  ' + p for p in problems), file=sys.stderr)
            sys.exit('有問題未解，產物未寫')
        for name, content in outputs.items():
            (D / name).write_text(content)
        print('產物已寫入 data/derived/archive-usage/')
    if problems:
        print('\n'.join('  ' + p for p in problems), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
