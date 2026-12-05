#!/usr/bin/env python3
"""《傅斯年遺札》全書函目：由三卷各印的全書目次投票取定，寫成母本 letters.tsv。

讀法（每卷 PDF 第 14 頁起印全書目次，1,286 號）：
  t1、t2、t3  三卷 PDF 的文字層（Acrobat Paper Capture），pdftotext -layout 取；
              第 2 卷 PDF 缺一頁目次（290–325 號），第 2 卷文字層錯字最多。
  g1、g3      第 1、3 卷目次頁的 Google Vision 辨讀（toc-gcv/v{1,3}/json，不進版控，
              由 --gcv 重跑）；第 3 卷是對開掃描以 CropBox 切頁，渲染要加 -cropbox。
逐號、逐附件列對五份讀法投票：正規化之後至少兩份相同且無並列者取之；投不出的，
須在 corrections.tsv 寫明取值與依據，否則建置失敗。

用法：
  build-fu-yizha-toc.py            重建 letters.tsv（讀 PDF 文字層與 GCV JSON）
  build-fu-yizha-toc.py --gcv      先渲染並送 GCV（已有結果的頁跳過），再重建
  build-fu-yizha-toc.py --check    只讀進版控的 letters.tsv、corrections.tsv、page-map.tsv
"""
import csv, json, re, subprocess, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data/raw/books/fu-sinian-yizha-2011'
MAT = ROOT / 'data/materials/fu-sinian-yizha'
GCV = MAT / 'toc-gcv'
LETTERS, CORR, PAGEMAP = MAT / 'letters.tsv', MAT / 'corrections.tsv', MAT / 'page-map.tsv'
GCV_TOOL = Path.home() / '.claude/skills/cjk-print-ocr/gcv_ocr.py'

TOTAL = 1286
TOC_PAGES = {1: (14, 82), 2: (14, 80), 3: (14, 82)}
# 錨點：函題含朱家驊、前端將來以函號引用者；建置與檢查都核它們的書頁與函題。
ANCHORS = {'27': ('朱家驊', 108), '95': ('朱家驊', 231), '277': ('朱家驊', 450),
           '511': ('朱家驊', 724), '624': ('朱家驊', 849), '624-1': ('朱家驊致傅斯年', 849),
           '624-2': ('朱家驊覆傅斯年', 850)}
FIELDS = ['id', 'no', 'seq', 'year', 'marker', 'toc_text', 'heading', 'form', 'date_printed',
          'book_page', 'volume', 'pdf_page', 'support', 'note']


def pdf(v):
    return RAW / f'傅斯年遺札-第{v}卷-2011.pdf'


# ---------- 解析 ----------
YEAR_RE = re.compile(r'^\s*一\s*九\s*[一二三四五六七八九〇Ｏ0Oo？?\s]{2,6}\s*年\s*$')
ENTRY_RE = re.compile(r'^\s*(\d[\d ]{0,5}?)\s*[.·．。,，、•‧]\s*(.*)$')
ATTACH_RE = re.compile(r'^\s*附\s*[一二三四五六七八九十]?\s*[:：]')
SUB_RE = re.compile(r'^\s*[（(]\s*[一二三四五六七八九十]+\s*[）)]')
PAGE_RE = re.compile(r'[(（]\s*([0-9OoIlL口丨 ]{1,7})\s*[)）]')
HEAD_JUNK = re.compile(r'[•·．.‧]?\s*(目\s*[錄緣]|傅\s*斯\s*年\s*遺\s*札)\s*[•·．.‧]?')
FOOT_JUNK = re.compile(r'[-一－—]\s*[xXvViIlLmM ]{2,}\s*[-一－—]?')


def is_noise(line):
    s = re.sub(r'[\s.·•．‧,，…]', '', line)
    if s in ('', '目錄', '目緣', '傅斯年遺札'):
        return True
    return bool(re.fullmatch(r'[-一－—]?[xXvViIlLmMＩ]+[-一－—]?', s))


def year_of(line):
    s = re.sub(r'\s', '', line)[:-1]
    m = dict(zip('〇Ｏ0Oo一二三四五六七八九？?', '00000123456789??'))
    return ''.join(m.get(c, '') for c in s)


def norm_page(raw):
    s = raw.replace(' ', '').translate(str.maketrans('OoIlL丨口', '0011111'))
    return int(s) if s.isdigit() else None


def strip_leader(s):
    s = PAGE_RE.sub('', s)
    s = re.sub(r'(?:[.．…·•‧]{2,}|…).*$', '', s)
    return re.sub(r'[\s.．…·•‧]+$', '', s).strip()


def parse(text, first_pdf_page):
    records, cur, year = [], None, None
    for pi, page in enumerate(text.split('\f')):
        for line in page.split('\n'):
            if is_noise(line):
                continue
            if YEAR_RE.match(line):
                year = year_of(line)
                continue
            m = ENTRY_RE.match(line)
            if m and not ATTACH_RE.match(line) and not SUB_RE.match(line):
                cur = {'no': int(m.group(1).replace(' ', '')), 'year': year,
                       'toc_pdf_page': first_pdf_page + pi, 'lines': [m.group(2)], 'attach': []}
                records.append(cur)
                continue
            if cur is None:
                continue
            if ATTACH_RE.match(line) or (cur['attach'] and SUB_RE.match(line)):
                cur['attach'].append(line.strip())
            elif cur['attach']:
                cur['attach'][-1] += ' ' + line.strip()
            else:
                cur['lines'].append(line.strip())
    out = {}
    for r in records:
        body = ' '.join(r['lines'])
        body = FOOT_JUNK.sub(' ', HEAD_JUNK.sub(' ', body))
        pages = [norm_page(x) for x in PAGE_RE.findall(body)]
        atts = []
        for a in r['attach']:
            a = FOOT_JUNK.sub(' ', HEAD_JUNK.sub(' ', a))
            ap = [norm_page(x) for x in PAGE_RE.findall(a)]
            atts.append({'title': strip_leader(a), 'page': ap[-1] if ap else None})
        if r['no'] in out:          # 正文首頁誤入目次範圍等情形：保留第一次
            continue
        out[r['no']] = {'year': r['year'], 'title': strip_leader(body),
                        'page': pages[-1] if pages else None, 'attach': atts}
    return out


def gcv_text(v):
    """GCV 逐頁 JSON 依座標重組成行（純文字輸出會把頁碼與函題拆開排）。"""
    import statistics
    pages = []
    for f in sorted((GCV / f'v{v}/json').glob('*.json')):
        d = json.loads(f.read_text())
        words = []
        for p in d.get('fullTextAnnotation', {}).get('pages', []):
            for b in p['blocks']:
                for para in b['paragraphs']:
                    for w in para['words']:
                        vs = w['boundingBox']['vertices']
                        ys = [q.get('y', 0) for q in vs]; xs = [q.get('x', 0) for q in vs]
                        words.append(((min(ys) + max(ys)) / 2, min(xs), max(xs), max(ys) - min(ys),
                                      ''.join(s['text'] for s in w['symbols'])))
        if not words:
            pages.append(''); continue
        h = statistics.median(w[3] for w in words) or 1
        words.sort()
        lines = []
        for w in words:
            if lines and abs(w[0] - lines[-1][0]) < h * 0.55:
                lines[-1][1].append(w)
            else:
                lines.append([w[0], [w]])
        text = []
        for _, ws in lines:
            ws.sort(key=lambda w: w[1])
            s, last = '', None
            for w in ws:
                if last is not None and w[1] - last > h * 0.6:
                    s += ' '
                s += w[4]; last = w[2]
            text.append(s)
        pages.append('\n'.join(text))
    return '\f'.join(pages) if pages else None


def readings():
    R = {}
    for v, (a, b) in TOC_PAGES.items():
        t = subprocess.run(['pdftotext', '-layout', '-f', str(a), '-l', str(b), str(pdf(v)), '-'],
                           capture_output=True, text=True, check=True).stdout
        R[f't{v}'] = parse(t, a)
    for v in (1, 3):
        t = gcv_text(v)
        if t:
            R[f'g{v}'] = parse(t, TOC_PAGES[v][0])
    return R


# ---------- 正規化與投票 ----------
DATE_FIX = [(r'(?<=[（(\s])[nU](?=\s*日)', '11'), (r'(?<=月)\s*[nU](?=\s*日)', '11'),
            (r'[I1l]\s*[O0o](?=\s*月)', '10'), (r'(?<=[（(\s])[Il](?=\s*[0-9月])', '1'),
            (r'(?<=[0-9])\s*[Il](?=\s*[0-9日月])', '1'), (r'(?<=[0-9])\s*(曰|目|口|鬥|H|自|B)(?=\s*[）)])', '日'),
            (r'(?<=月)\s*[Il](?=\s*[0-9日])', '1')]
CHAR_FIX = str.maketrans({'硏': '研', '屮': '中', '｀': '、', '(': '（', ')': '）', ',': '、', '，': '、',
                          ':': '：', '‧': '·', '－': '一', '<': '〈', '>': '〉'})


def clean(t):
    """顯示用：去掉 CJK 間的空白，Latin 詞間留一個空格；日期中的常見辨讀錯回正。"""
    t = t.translate(CHAR_FIX)
    for pat, rep in DATE_FIX:
        t = re.sub(pat, rep, t)
    t = re.sub(r'(?<=月)\s*[問闇誾](?=）)', '間', t)
    t = re.sub(r'(?<=[）\u4e00-\u9fff])\s*口\s*(?=[0-9]\s*月)', '（1', t)   # 文字層把「（1」兩字讀成一個「口」：口1月＝（11月
    t = re.sub(r'\s+', ' ', t).strip()
    t = re.sub(r'(?<=[^\x00-\x7f])\s+|\s+(?=[^\x00-\x7f])', '', t)
    t = re.sub(r'(?<=[0-9])\s+(?=[0-9])', '', t)
    return t


def key(t):
    return re.sub(r'\s', '', clean(t))


def _k(v):
    return key(v) if isinstance(v, str) else v


def vote(values):
    """兩組引擎對決。values: {讀法: 值}；回傳（取值, 支持等級）。

    GCV 兩卷是同一引擎，錯也錯在同一處（掉罕用字、輸出簡化字），只算一票；Acrobat 文字層
    三卷取多數。等級：GA＝兩組一致；A＝兩組不一致或缺 GCV，而第 1、3 卷文字層（兩份不同
    掃描）一致；G＝缺文字層多數、GCV 兩卷一致且文字層無反對者；其餘回 None，須人工校訂。
    """
    vals = {k: v for k, v in values.items() if v not in (None, '')}
    g = [vals[k] for k in ('g1', 'g3') if k in vals]
    t = [vals[k] for k in ('t1', 't3', 't2') if k in vals]
    gk = {_k(v) for v in g}
    gv = g[0] if len(gk) == 1 else None
    tc = Counter(_k(v) for v in t)
    tv = None
    if tc:
        (best, n), *rest = tc.most_common()
        if (n >= 2 and not (rest and rest[0][1] == n)) or (len(t) == 1 and gv is None):
            tv = next(v for v in t if _k(v) == best)
    disp = lambda v: clean(v) if isinstance(v, str) else v
    if gv is not None and tv is not None and _k(gv) == _k(tv):
        return disp(gv), 'GA'
    if 't1' in vals and 't3' in vals and _k(vals['t1']) == _k(vals['t3']):
        return disp(vals['t1']), 'A'
    if gv is not None and len(g) == 2 and not t:
        return disp(gv), 'G'
    return None, None


MARKER_RE = re.compile(r'^附\s*([一二三四五六七八九十]?)\s*[:：]\s*')
SUBM_RE = re.compile(r'^[（(]\s*([一二三四五六七八九十]+)\s*[）)]\s*')
DATE_RE = re.compile(r'（([^（）]*?(?:月|年|春|夏|秋|冬|間|初|底|中旬|上旬|下旬)[^（）]*?)）$')
FORM_RE = re.compile(r'（([^（）]*?)）')


def split_title(t):
    """函題 → heading（收發信方）、form（電、抄件⋯⋯）、date_printed（目次所印月日）。"""
    date = ''
    m = DATE_RE.search(t)
    if m:
        date, t = m.group(1), t[:m.start()]
    forms = FORM_RE.findall(t)
    heading = FORM_RE.sub('', t).strip()
    return heading, '、'.join(forms), date


def build_rows(R):
    rows = []
    for no in range(1, TOTAL + 1):
        have = {k: R[k][no] for k in R if no in R[k]}
        title, ts = vote({k: h['title'] for k, h in have.items()})
        page, ps = vote({k: h['page'] for k, h in have.items()})
        year, ys = vote({k: h['year'] for k, h in have.items()})
        natt, ns = vote({k: len(h['attach']) or 'none' for k, h in have.items()})
        natt = 0 if natt in (None, 'none') else natt
        rows.append({'id': str(no), 'no': no, 'seq': 0, 'year': year, 'marker': '', 'toc_text': title,
                     'book_page': page, 'support': _support(ts, ps), 'note': '',
                     '_ok': {'toc_text': ts, 'book_page': ps, 'year': ys, 'attach_count': ns}})
        for i in range(natt):
            sub = {k: h['attach'][i] for k, h in have.items() if len(h['attach']) == natt}
            raw_t = {k: clean(a['title']).replace(' ', '') if not re.search('[A-Za-z]', a['title'])
                     else clean(a['title']) for k, a in sub.items()}
            marker = ''
            for k in ('g1', 'g3', 't1', 't3', 't2'):
                if k in raw_t:
                    m = MARKER_RE.match(raw_t[k])
                    sm = SUBM_RE.match(MARKER_RE.sub('', raw_t[k]))
                    marker = (('附' + m.group(1)) if m else '') + (f'（{sm.group(1)}）' if sm else '')
                    break
            stripped = {k: SUBM_RE.sub('', MARKER_RE.sub('', t)).strip() for k, t in raw_t.items()}
            at, ats = vote(stripped)
            ap, aps = vote({k: a['page'] for k, a in sub.items()})
            rows.append({'id': f'{no}-{i + 1}', 'no': no, 'seq': i + 1, 'year': year, 'marker': marker,
                         'toc_text': at, 'book_page': ap, 'support': _support(ats, aps), 'note': '',
                         '_ok': {'toc_text': ats, 'book_page': aps}})
    return rows


def _support(*levels):
    order = {'GA': 0, 'A': 1, 'G': 2, None: 3}
    worst = max(levels, key=lambda x: order[x])
    return worst or ''


def load_tsv(path):
    with open(path, newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def page_map():
    return [{k: (int(v) if re.fullmatch(r'-?\d+', v) else v) for k, v in r.items()} for r in load_tsv(PAGEMAP)]


def locate(book_page, pm):
    for r in pm:
        if r['book_first'] <= book_page <= r['book_last']:
            return r['volume'], book_page + r['offset']
    return '', ''


def apply_corrections(rows):
    corr = load_tsv(CORR) if CORR.exists() else []
    by_id = {r['id']: r for r in rows}
    for c in corr:
        r = by_id.get(c['id'])
        if r is None:
            sys.exit(f'corrections.tsv：{c["id"]} 不在函目裡')
        f = c['field']
        val = int(c['value']) if f == 'book_page' else c['value']
        r[f] = val
        if '_ok' in r and f in r['_ok']:
            r['_ok'][f] = 'C'
            r['support'] = 'C'
    return corr


def finish(rows):
    pm = page_map()
    for r in rows:
        h, form, date = split_title(r['toc_text'] or '')
        r['heading'], r['form'], r['date_printed'] = h, form, date
        r['volume'], r['pdf_page'] = locate(r['book_page'], pm) if isinstance(r['book_page'], int) else ('', '')


def write(rows):
    with open(LETTERS, 'w', newline='') as f:
        w = csv.DictWriter(f, FIELDS, delimiter='\t', extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


# ---------- 檢查（只讀進版控的三檔） ----------
def check(rows=None):
    errs = []
    rows = rows or load_tsv(LETTERS)
    pm = page_map()
    ids = [r['id'] for r in rows]
    if len(ids) != len(set(ids)):
        errs.append('id 重複：' + ', '.join(sorted({i for i in ids if ids.count(i) > 1})))
    mains = [int(r['no']) for r in rows if str(r['seq']) == '0']
    if sorted(mains) != list(range(1, TOTAL + 1)):
        miss = sorted(set(range(1, TOTAL + 1)) - set(mains))
        errs.append(f'主號應 1–{TOTAL} 各一次；缺 {miss[:20]}，共 {len(mains)} 列')
    mainset = set(mains)
    last_page, last_no = 0, 0
    for r in rows:
        no, seq = int(r['no']), int(r['seq'])
        if seq and no not in mainset:
            errs.append(f'{r["id"]}：附件無母號')
        if no < last_no:
            errs.append(f'{r["id"]}：函號倒退')
        try:
            bp = int(r['book_page'])
        except (TypeError, ValueError):
            errs.append(f'{r["id"]}：書頁空白'); continue
        if bp < last_page:
            errs.append(f'{r["id"]}：書頁 {bp} 小於前一列 {last_page}')
        vol, pp = locate(bp, pm)
        if str(r['volume']) != str(vol) or str(r['pdf_page']) != str(pp):
            errs.append(f'{r["id"]}：卷與 PDF 頁應為 {vol}/{pp}，母本寫 {r["volume"]}/{r["pdf_page"]}')
        if not r['toc_text'] or not r['year']:
            errs.append(f'{r["id"]}：函題或年份空白')
        last_page, last_no = bp, no
    by_id = {r['id']: r for r in rows}
    for aid, (needle, bp) in ANCHORS.items():
        r = by_id.get(aid)
        if r is None or needle not in r['toc_text'] or int(r['book_page']) != bp:
            errs.append(f'錨點 {aid} 應含「{needle}」、書頁 {bp}，母本為 {r and (r["toc_text"], r["book_page"])}')
    if CORR.exists():
        for c in load_tsv(CORR):
            r = by_id.get(c['id'])
            if c['field'] == 'attach_count':    # 母本無此欄：數該號的附件列
                got = sum(1 for x in rows if x['id'].startswith(c['id'] + '-'))
                if r is None or str(got) != c['value']:
                    errs.append(f'校訂 {c["id"]} attach_count={c["value"]}，母本附件 {got} 列')
            elif r is None or str(r[c['field']]) != c['value']:
                errs.append(f'校訂 {c["id"]} {c["field"]}={c["value"]} 未反映在母本')
            if not c.get('basis'):
                errs.append(f'校訂 {c["id"]} {c["field"]} 未寫依據')
    if errs:
        print('\n'.join(errs[:60]), file=sys.stderr)
        sys.exit(f'函目檢查：{len(errs)} 處不符')
    print(f'函目檢查通過：主號 {len(mains)}、附件 {len(rows) - len(mains)}、錨點 {len(ANCHORS)}')


def run_gcv():
    for v in (1, 3):
        pages = GCV / f'pages-v{v}'
        pages.mkdir(parents=True, exist_ok=True)
        a, b = TOC_PAGES[v]
        if len(list(pages.glob('*.png'))) < b - a + 1:
            subprocess.run(['pdftoppm', '-cropbox', '-r', '400', '-gray', '-png', '-f', str(a), '-l', str(b),
                            str(pdf(v)), str(pages / f'v{v}')], check=True)
        subprocess.run(['/usr/bin/python3', str(GCV_TOOL), '--out', str(GCV / f'v{v}'), str(pages)], check=True)


def main():
    if '--check' in sys.argv:
        return check()
    if '--gcv' in sys.argv:
        run_gcv()
    R = readings()
    rows = build_rows(R)
    apply_corrections(rows)
    bad = [(r['id'], f) for r in rows for f, ok in r['_ok'].items() if ok is None]
    if bad:
        print(f'投不出、也沒有校訂的欄位 {len(bad)} 處：', file=sys.stderr)
        by_id = {r['id']: r for r in rows}
        for rid, f in bad:
            no = int(rid.split('-')[0]); seq = int(rid.split('-')[1]) if '-' in rid else 0
            src = {}
            for k in R:
                h = R[k].get(no)
                if not h:
                    continue
                if seq == 0:
                    src[k] = h['title'] if f == 'toc_text' else h['page'] if f == 'book_page' else h['year'] if f == 'year' else len(h['attach'])
                elif len(h['attach']) >= seq:
                    a = h['attach'][seq - 1]
                    src[k] = a['title'] if f == 'toc_text' else a['page']
            print(f'{rid}\t{f}\t{json.dumps(src, ensure_ascii=False)}', file=sys.stderr)
        sys.exit(1)
    finish(rows)
    check(rows)
    write(rows)
    print(f'寫入 {LETTERS.relative_to(ROOT)}：{len(rows)} 列')


if __name__ == '__main__':
    main()
