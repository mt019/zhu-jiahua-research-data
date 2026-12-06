#!/usr/bin/python3
"""《傅斯年遺札》公開投影：函目、典藏號、收發關係、《遺札》編按與逐函正文，供前端「傅斯年往來函電」頁。

站主 2026-12-06 令「全部上線」：全部 1,434 列函目公開；正文除已校訂者（texts/<號>.txt）外，
一律以未校辨讀稿狀態公開。《遺札》編者文字照錄，前端標「《遺札》編按」附書頁。

讀：data/materials/fu-sinian-yizha/ 的 letters.tsv、holdings.tsv、relations.tsv、zhu-relations.tsv、
    editor-notes.tsv、page-map.tsv、texts/*.txt、site-notes/*.tsv（只出 confidence=high），
    以及 vision/v{1,2,3}.boxes.tsv（不進版控；正文由 build-fu-yizha-holdings.py 的 segment() 切出）。
產：data/processed/fu-yizha/index.json（函目）、v1.json、v2.json、v3.json（逐函正文與編按）。

不出：support、raw_*、assign、confidence、basis、mention_gist 等工作欄位。

用法：
  build-fu-yizha-public.py           重建
  build-fu-yizha-public.py --check   只讀進版控的產物，核列數、鍵、工作用語（接 validate）
"""
import csv, importlib.util, json, re, sys, collections
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAT = REPO / 'data/materials/fu-sinian-yizha'
OUT = REPO / 'data/processed/fu-yizha'

BANNED_KEYS = ['support', 'raw_vision', 'raw_text', 'assign', 'confidence', 'basis', 'mention_gist',
               'evidence', 'evidence_found', 'segmented', 'pdf_page', 'pdfPage']
BANNED_WORDS = ['agent', 'sonnet', 'haiku', '本倉', '資料層', '快照', '前端', '待站主', '/Users/', 'scratchpad',
                'GCV', 'TODO']   # 函文含英文（guessed、vision），英文字不列

SOURCE = {
    'id': 'SRC-fu-sinian-yizha-2011',
    'title': '傅斯年遺札',
    'editors': '王汎森、潘光哲、吳政上主編',
    'publisher': '中央研究院歷史語言研究所',
    'place': '臺北',
    'year': 2011,
    'volumes': 3,
}
STATUS = {
    'verified': '校訂稿：據原書頁圖逐字校對。',
    'draft': '未校辨讀稿：據原書掃描頁機器辨讀，未逐字校對，引用請核原書。',
    'attached': '附件，正文併見本函。',
    'none': '原書正文未切出，僅列函目。',
}


def tsv(p, raw=False):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t',
                               quoting=csv.QUOTE_NONE if raw else csv.QUOTE_MINIMAL))


def load_holdings_module():
    spec = importlib.util.spec_from_file_location('fyh', Path(__file__).with_name('build-fu-yizha-holdings.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def page_mapper():
    rows = tsv(MAT / 'page-map.tsv')
    def book_page(v, pdf):
        for r in rows:
            if r['volume'] != str(v):
                continue
            off = int(r['offset'])
            b = pdf - off
            if int(r['book_first']) <= b <= int(r['book_last']):
                return b
        return None
    return book_page


def paragraphs(m, v, body, book_page_of):
    """把 segment() 的逐行正文併成段。原書段落之首行或懸排或齊頭，縮排不可靠；以前一行是否
    排滿判斷：前一行右端距版心右緣超過約一字半者，該段到此為止。段內換頁記在 breaks（字元位置、書頁）。"""
    pages = m.load_pages(v)
    geo, right = {}, {}
    for p, lines in pages.items():
        brows, _, crows = m.split_page(lines)
        xs1 = []
        for r in brows + crows:
            x1 = max(l['x1'] for l in r)
            xs1.append(x1)
            geo[(p, m.rowtext(r))] = x1
            geo[(p, m.fix(m.rowtext(r)))] = x1
        xs1.sort()
        right[p] = xs1[int(len(xs1) * 0.8)] if xs1 else 1.0
    out, cur_page, ended = [], None, True
    for p, t in body:
        x1 = geo.get((p, t))
        t = m.fix(t).strip()
        if not t:
            continue
        newpage = p != cur_page
        cur_page = p
        if ended or not out:
            out.append({'t': t, 'breaks': [[0, book_page_of(v, p)]] if newpage else []})
        else:
            prev = out[-1]['t']
            sep = ' ' if re.search(r'[A-Za-z0-9,.;:!?]$', prev) and re.match(r'^[A-Za-z0-9(]', t) else ''
            if newpage:
                out[-1]['breaks'].append([len(prev) + len(sep), book_page_of(v, p)])
            out[-1]['t'] = prev + sep + t
        ended = x1 is None or x1 < right[p] - 0.04
    for o in out:
        if not o['breaks']:
            del o['breaks']
    return out


def verified_text(no):
    """校訂稿：一行一段；〔頁N〕行記為下一段的換頁點。"""
    p = MAT / 'texts' / f'{no}.txt'
    if not p.exists():
        return None
    out, pending = [], None
    for line in p.read_text(encoding='utf-8').splitlines():
        mm = re.match(r'^#?\s*〔頁(\d+)〕\s*$', line)
        if mm:
            pending = int(mm.group(1))
            continue
        if line.startswith('#') or not line.strip():
            continue
        t = line.rstrip()
        if pending and out and not re.search(r'[。」』）！？：]$', out[-1]['t']):   # 換頁處段未完，接回上一段
            out[-1].setdefault('breaks', []).append([len(out[-1]['t']), pending])
            out[-1]['t'] += t
            pending = None
            continue
        o = {'t': t}
        if pending:
            o['breaks'] = [[0, pending]]
            pending = None
        out.append(o)
    return out


def site_notes(no):
    p = MAT / 'site-notes' / f'{no}.tsv'
    if not p.exists():
        return []
    return [dict(n=int(r['no']), category=r['category'], anchor=r['anchor'], note=r['note'], sources=r['sources'])
            for r in tsv(p) if r['confidence'] == 'high']


def build():
    m = load_holdings_module()
    book_page_of = page_mapper()
    letters = tsv(MAT / 'letters.tsv')
    hold = {r['id']: r for r in tsv(MAT / 'holdings.tsv')}
    rel = {r['id']: r for r in tsv(MAT / 'relations.tsv')}
    zrel = {r['id']: r for r in tsv(MAT / 'zhu-relations.tsv')}
    notes = collections.defaultdict(list)
    for r in tsv(MAT / 'editor-notes.tsv', raw=True):
        if r['kind'] not in ('source', 'footnote'):
            continue   # inline、supplied 在正文裡，不另列
        notes[r['id']].append(dict(kind=r['kind'], marker=r['marker'],
                                   page=book_page_of(int(r['volume']), int(r['pdf_page'])), text=r['text']))

    index, shards = [], {1: {}, 2: {}, 3: {}}
    stats = collections.Counter()
    for v in (1, 2, 3):
        lv = [r for r in letters if r['volume'] == str(v)]
        seg = m.segment(v, lv)
        for r in lv:
            lid = r['id']
            h, rl, z = hold.get(lid, {}), rel.get(r['no'], {}) if r['seq'] == '0' else {}, zrel.get(lid, {})
            entry = dict(
                id=lid, no=int(r['no']), seq=int(r['seq']), volume=v, page=int(r['book_page']),
                year=r['year'] or None, heading=r['heading'] or r['toc_text'], marker=r['marker'] or None,
                form=r['form'] or None, date=r['date_printed'] or None,
                senders=rl.get('senders') or None, act=rl.get('act') or None, recipients=rl.get('recipients') or None,
                holding=dict(kind=h.get('kind') or 'none', id=h.get('holding') or None, oldId=h.get('old_id') or None),
                zhu=None, status='none', notes=len(notes.get(lid, [])),
            )
            if z:
                entry['zhu'] = dict(role=z['zhu_role'],
                                    replyTo=z['reply_to'] or None, forwarded=z['forwarded'] or None,
                                    encloses=z['encloses'] or None)
            if r['seq'] == '0':
                vt = verified_text(r['no'])
                s = seg.get(int(r['no']))
                if vt:
                    body, entry['status'] = vt, 'verified'
                elif s and s['body']:
                    body = paragraphs(m, v, s['body'], book_page_of)
                    entry['status'] = 'draft'
                else:
                    body = []
                if body:
                    shards[v][lid] = dict(body=body, editorNotes=notes.get(lid, []), siteNotes=site_notes(r['no']))
                    entry['siteNotes'] = len(shards[v][lid]['siteNotes'])
            else:
                entry['status'] = 'attached'   # 附件正文在本函正文之內
                if notes.get(lid):
                    shards[v][lid] = dict(body=[], editorNotes=notes[lid], siteNotes=[])
            stats[entry['status']] += 1
            index.append(entry)
    OUT.mkdir(parents=True, exist_ok=True)
    doc = dict(source=SOURCE, status=STATUS, count=len(index), letters=index)
    (OUT / 'index.json').write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    for v, sh in shards.items():
        (OUT / f'v{v}.json').write_text(json.dumps(sh, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'函目 {len(index)} 列；正文 {dict(stats)}；各卷正文 {[len(s) for s in shards.values()]}')
    check()


def check(paths=None):
    errs = []
    idx_p = OUT / 'index.json'
    paths = paths or [idx_p] + [OUT / f'v{v}.json' for v in (1, 2, 3)]
    for p in paths:
        if not p.exists():
            errs.append(f'缺 {p.name}')
            continue
        raw = p.read_text(encoding='utf-8')
        for k in BANNED_KEYS:
            if f'"{k}"' in raw:
                errs.append(f'{p.name} 帶工作欄位 {k}')
        for w in BANNED_WORDS:
            if w in raw:
                errs.append(f'{p.name} 含工作用語「{w}」')
    if idx_p.exists() and idx_p in paths:
        doc = json.loads(idx_p.read_text(encoding='utf-8'))
        n_letters = sum(1 for _ in open(MAT / 'letters.tsv', encoding='utf-8')) - 1
        if doc['count'] != n_letters or len(doc['letters']) != n_letters:
            errs.append(f'函目列數 {len(doc["letters"])} 與 letters.tsv {n_letters} 不符')
        ids = [e['id'] for e in doc['letters']]
        if len(set(ids)) != len(ids):
            errs.append('函目 id 重複')
        bodies = {}
        for v in (1, 2, 3):
            vp = OUT / f'v{v}.json'
            if vp.exists():
                bodies.update(json.loads(vp.read_text(encoding='utf-8')))
        for e in doc['letters']:
            if e['status'] in ('draft', 'verified') and not bodies.get(e['id'], {}).get('body'):
                errs.append(f'#{e["id"]} 標有正文而分卷檔無正文')
            if e['status'] not in STATUS:
                errs.append(f'#{e["id"]} 狀態 {e["status"]} 不在封閉集合')
        if not any(e['status'] == 'verified' for e in doc['letters']):
            errs.append('無任何校訂稿（#681 應為 verified）')
    for e in errs[:30]:
        print('✗', e)
    if errs:
        print(f'build-fu-yizha-public --check：{len(errs)} 項錯')
        sys.exit(1)
    print('build-fu-yizha-public --check：通過')


if __name__ == '__main__':
    if '--check' in sys.argv:
        extra = [Path(a) for a in sys.argv[1:] if a != '--check']
        check(extra or None)
    else:
        build()
