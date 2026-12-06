#!/usr/bin/python3
"""《傅斯年遺札》公開投影：函目、典藏號、收發關係、《遺札》編按、逐函正文與檢索語料，供前端「傅斯年往來函電」頁。

站主 2026-12-06 令「全部上線」：全部 1,434 列函目公開；正文除已校訂者（texts/<號>.txt）外，
一律以未校辨讀稿狀態公開。《遺札》編者文字照錄，前端標「《遺札》編按」附書頁。

讀：data/materials/fu-sinian-yizha/ 的 letters.tsv、holdings.tsv、relations.tsv、zhu-relations.tsv、
    editor-notes.tsv、page-map.tsv、texts/*.txt、site-notes/*.tsv（只出 confidence=high），
    data/materials/register/names.tsv（人名），~/.claude/skills/cjk-print-ocr/variants.tsv（異體字，同 build-search-corpus.mjs），
    以及 vision/v{1,2,3}.boxes.tsv（不進版控；正文由 build-fu-yizha-holdings.py 的 segment() 切出）。
產：data/processed/fu-yizha/index.json（函目）、v1.json、v2.json、v3.json（逐函正文與編按）、search.json（檢索語料）。

正文段落格式 {t, ann:[{type, start, end, ...}]}：standoff 標註，位置以 JS 字串索引（UTF-16 碼元）計，
型別為封閉集合 ANN_TYPES，見 data/materials/fu-sinian-yizha/README.md「公開投影」節。
標點、註號、引號的正規化在 fu_yizha_text.py。

不出：support、raw_*、assign、confidence、basis、mention_gist 等工作欄位。

用法：
  build-fu-yizha-public.py           重建，印各類正規化計數
  build-fu-yizha-public.py --check   只讀進版控的產物，核列數、鍵、標註、檢索語料（接 validate）
"""
import csv, importlib.util, json, re, sys, collections, os
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fu_yizha_text as T  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MAT = REPO / 'data/materials/fu-sinian-yizha'
OUT = REPO / 'data/processed/fu-yizha'
NAMES = REPO / 'data/materials/register/names.tsv'
VARIANTS = Path(os.environ.get('HOME', '')) / '.claude/skills/cjk-print-ocr/variants.tsv'

BANNED_KEYS = ['support', 'raw_vision', 'raw_text', 'assign', 'confidence', 'basis', 'mention_gist',
               'evidence', 'evidence_found', 'segmented', 'pdf_page', 'pdfPage', 'breaks']
BANNED_WORDS = ['agent', 'sonnet', 'haiku', '本倉', '資料層', '快照', '前端', '待站主', '/Users/', 'scratchpad',
                'GCV', 'TODO']   # 函文含英文（guessed、vision），英文字不列

# 段落標註型別：型別 → 必備屬性（start、end 之外）。新增型別只在這裡登記一處。
ANN_TYPES = {
    'pageBreak': {'page': (int, type(None))},          # 零寬；自此字元起為該書頁
    'noteRef': {'note': (int,)},                       # 零寬；註號插在此位置之前；note 為本函 editorNotes 序（0 起）
    'person': {'id': (str,)},                          # 人名區間；可帶 ambiguous: true
    'attachmentHeading': {'id': (str,)},               # 整段為附件題，id 為附件函號（如 624-1）
}

# 檢查上限：正規化後仍殘留者，以 2026-12-06 重建所量為上限，只准減不准增
LIMITS = {'apos_cjk': 20, 'quote_unbalanced_letters': 90}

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
STATUS_LABEL = {'verified': '校訂稿', 'draft': '未校辨讀稿', 'attached': '未校辨讀稿', 'none': '僅列函目'}

# 人名：relations.tsv 收發方與 names.tsv 的 display。非人名與機構不收；同為常用詞者標 ambiguous 不連結
NOT_PERSON = {'工程', '辦法', '友人', '廣元', '國史辦法', '旅費標準', '北京大學', '代蔡元培'}
AMBIGUOUS = {'陳述', '方策', '向達'}
ORG_SUFFIX = re.compile(r'(長|先生|夫婦|同人|同仁|稿|函|單|書|處|會|院|所|局|館|部|社|府|團|報|校|室|界|司|廳|員|會議|批|記者|編輯)$')
ORG_LATIN = re.compile(r'Inc|Ltd|&|Noble|Ecole|École|Society|University|Museum|Company|Sons|Dept', re.I)


def tsv(p, raw=False):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t',
                               quoting=csv.QUOTE_NONE if raw else csv.QUOTE_MINIMAL))


def u16(s, i):
    """Python 字元位置 → JS（UTF-16）字串索引。"""
    return i + sum(1 for ch in s[:i] if ord(ch) > 0xFFFF)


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


def page_geometry(m, v):
    """每卷一次：行框左右端，與各頁版心左緣（x0 第 20 百分位）、右緣（x1 第 80 百分位）。"""
    pages = m.load_pages(v)
    geo, left, right = {}, {}, {}
    for p, lines in pages.items():
        brows, _, crows = m.split_page(lines)
        xs0, xs1 = [], []
        for r in brows + crows:
            x0, x1 = min(l['x0'] for l in r), max(l['x1'] for l in r)
            xs0.append(x0)
            xs1.append(x1)
            geo[(p, m.rowtext(r))] = (x0, x1)
        xs0.sort()
        xs1.sort()
        left[p] = xs0[int(len(xs0) * 0.2)] if xs0 else 0.0
        right[p] = xs1[int(len(xs1) * 0.8)] if xs1 else 1.0
    return dict(geo=geo, left=left, right=right)


# 署名、日期、敬語行：單獨縮進的行，前文未以標點收時，須像這類行才另起一段
CLOSING = re.compile(r'斯年|敬上|謹上|謹啟|敬啟|頓首|[上啟叩]$|[\d一二三四五六七八九十廿卅〇]\s*[年月日]|\d{4}|Sincerely|Yours')


def load_glyph_fixes():
    """glyph-fixes.tsv：對頁圖核過的辨讀錯字，限定卷、PDF 頁與範圍（body 正文行、note 編按），以含上下文的字串替換。"""
    p = MAT / 'glyph-fixes.tsv'
    return tsv(p) if p.exists() else []


GLYPH_FIXES = load_glyph_fixes()


def apply_glyph_fixes(v, pdf, scope, t, stats):
    for r in GLYPH_FIXES:
        if r['volume'] == str(v) and r['pdf_page'] == str(pdf) and r['scope'] == scope and r['wrong'] in t:
            t = t.replace(r['wrong'], r['right'])
            stats['glyph_fixed'] += 1
    return t


def draft_body(m, v, body, book_page_of, G, fn_by_page, stats, sample):
    """segment() 的逐行正文 → 段落（內部格式：t、breaks [(位置, 書頁)]、marks [(位置, 註序)]）。

    逐行先正規化（頁眉殘片、漢字旁的半形句點、註號），再依版面併段：
      - 無書頁的頁（夾頁勘誤，第 3 卷 PDF 714）整頁略去；
      - 前一行右端距版心右緣超過約一字半者，段落到此為止（原書首行懸排與齊頭並見，縮排不可靠）；
      - 左端縮進超過版寬兩成者（署名、日期、右齊的地址行）自成一段；
      - 行首為附件題（附一：）者另起一段；行首為列點（一、（一））且前文以句末標點收者另起一段。
    """
    lines = []
    for p, t in body:
        if book_page_of(v, p) is None:
            stats['errata_lines_dropped'] += 1
            continue
        x0, x1 = G['geo'].get((p, t), (None, None))
        t = apply_glyph_fixes(v, p, 'body', m.fix(t).strip(), stats)
        t, k = T.strip_runhead(t)
        stats['runhead_removed'] += k
        t = t.strip()
        if t:
            lines.append([p, t, x0, x1, []])
    english = T.is_english(''.join(l[1] for l in lines))
    if english:
        stats['english_letters'] += 1
    if True:   # 中文規則逐行套：英文行（拉丁字母多於漢字兩倍者）不動
        for l in lines:
            l.append(T.is_english(l[1]))
            if not l[5]:
                l[1] = T.clean_dots(l[1], stats)
        # 註號候選：逐行找，依頁分組配對
        lone = T.lone_quotes([l[1] for l in lines])
        cands = []   # (行序, 位置, 類別, 數字)
        for li, l in enumerate(lines):
            if l[5]:
                continue
            mine = {i for x, i in lone if x == li}
            cands += [(li, i, k, d) for i, k, d in T.find_candidates(l[1], True, mine)]
        bypage = collections.defaultdict(list)
        for c in cands:
            bypage[lines[c[0]][0]].append(c)
        remove = collections.defaultdict(dict)   # 行序 → {位置: 註序或 None}
        for p, cs in bypage.items():
            ords = [o for o, _ in fn_by_page.get(p, [])]
            o2idx = dict(fn_by_page.get(p, []))
            pair, rm = T.match_page([(i, k, d) for _, i, k, d in cs], ords)
            for k_, c in enumerate(cs):
                kind = c[2]
                if k_ in pair:
                    stats[f'mark_linked_{kind}'] += 1
                    remove[c[0]][c[1]] = o2idx[pair[k_]]
                    if len(sample) < 400:
                        sample.append(dict(page=p, kind=kind, line=lines[c[0]][1], pos=c[1], linked=True))
                elif k_ in rm:
                    stats[f'mark_removed_unmatched_{kind}'] += 1
                    remove[c[0]][c[1]] = None
                    if len(sample) < 400:
                        sample.append(dict(page=p, kind=kind, line=lines[c[0]][1], pos=c[1], linked=False))
                else:
                    stats[f'mark_kept_{kind}'] += 1
        for li, rm in remove.items():
            t = lines[li][1]
            out, marks = [], []
            for i, ch in enumerate(t):
                if i in rm:
                    if rm[i] is not None:
                        marks.append((len(out), rm[i]))
                    continue
                out.append(ch)
            lines[li][1] = ''.join(out)
            lines[li][4] = marks
        n_fn = sum(len(x) for x in fn_by_page.values())
        stats['footnotes_on_draft_letters'] += n_fn

    lines = [l for l in lines if l[1].strip()]
    ind = [l[2] is not None and l[2] > G['left'].get(l[0], 0) + 0.2 for l in lines]
    out, ended = [], True
    prev_page = None
    for li, (p, t, x0, x1, marks, _en) in enumerate(lines):
        newpage = p != prev_page
        prev_page = p
        # 單獨一行縮進者（署名、日期）自成一段；連續數行縮進者是版面另一欄或地址塊，照排滿規則併
        standalone = (ind[li] and len(re.sub(r'[\W_]', '', t)) >= 2
                      and not (li > 0 and ind[li - 1] and lines[li - 1][0] == p)
                      and not (li + 1 < len(lines) and ind[li + 1] and lines[li + 1][0] == p)
                      and (not out or re.search(r'[。！？」』）：:.!?,，]$', out[-1]['t']) or CLOSING.search(t)))
        start = ended or not out or standalone or T.ATTACH_HEAD.match(t)
        if not start and T.LIST_HEAD.match(t) and re.search('[。；：！？」]$', out[-1]['t']):
            start = True
            stats['para_split_list'] += 1
        if not start and T.ATTACH_HEAD.match(t):
            stats['para_split_attach'] += 1
        if start:
            out.append({'t': t, 'breaks': [(0, book_page_of(v, p))] if newpage else [], 'marks': list(marks)})
        else:
            prev = out[-1]['t']
            sep = ' ' if re.search(r'[A-Za-z0-9,.;:!?]$', prev) and re.match(r'^[A-Za-z0-9(]', t) else ''
            off = len(prev) + len(sep)
            if newpage:
                out[-1]['breaks'].append((off, book_page_of(v, p)))
            out[-1]['marks'] += [(off + a, b) for a, b in marks]
            out[-1]['t'] = prev + sep + t
        ended = x1 is None or x1 < G['right'].get(p, 1.0) - 0.04 or standalone
    for o in out:
        if T.is_english(o['t']):
            o['lang'] = 'en'
    zh = [o for o in out if not o.get('lang')]
    if zh:
        texts = T.convert_quotes([o['t'] for o in zh], stats)
        for o, t in zip(zh, texts):
            o['t'] = t
    return out, english


def verified_body(no, footnote_idx):
    """校訂稿：一行一段；〔頁N〕行記為下一段的換頁點；[編按N] 轉為本函第 N 條腳註的註號。"""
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
        marks = []
        while True:
            mk = T.INLINE_NOTE.search(t)
            if not mk:
                break
            k = int(mk.group(1)) - 1
            t = t[:mk.start()] + t[mk.end():]
            if 0 <= k < len(footnote_idx):
                marks.append((mk.start(), footnote_idx[k]))
        if pending and out and not re.search(r'[。」』）！？：]$', out[-1]['t']):   # 換頁處段未完，接回上一段
            off = len(out[-1]['t'])
            out[-1]['breaks'].append((off, pending))
            out[-1]['marks'] += [(off + a, b) for a, b in marks]
            out[-1]['t'] += t
            pending = None
            continue
        out.append({'t': t, 'breaks': [(0, pending)] if pending else [], 'marks': marks})
        pending = None
    return out


def site_notes(no):
    p = MAT / 'site-notes' / f'{no}.tsv'
    if not p.exists():
        return []
    return [dict(n=int(r['no']), category=r['category'], anchor=r['anchor'], note=r['note'], sources=r['sources'])
            for r in tsv(p) if r['confidence'] == 'high']


def split_names(s):
    out = []
    for n in re.split(r'[、，,]', s or ''):
        n = n.strip()
        n = re.sub(r'等$', '', n)
        if n:
            out.append(n)
    return out


def is_person(n):
    if n in NOT_PERSON or '函' in n or '稿' in n:
        return False
    if re.fullmatch(r'[一-鿿]{2,4}', n):
        return not ORG_SUFFIX.search(n)
    if re.search(r'[A-Za-z]', n):
        return not ORG_LATIN.search(n) and not re.search(r'[一-鿿]', n)
    return False


def name_inventory(rel_rows):
    names = set()
    for r in rel_rows:
        for f in ('senders', 'recipients'):
            names.update(n for n in split_names(r[f]) if is_person(n))
    for line in open(NAMES, encoding='utf-8'):
        if line.startswith('#') or line.startswith('sort\t'):
            continue
        cols = line.rstrip('\n').split('\t')
        if len(cols) > 1 and cols[1].strip():
            names.add(cols[1].strip())
    mention = sorted((n for n in names if re.fullmatch(r'[一-鿿]{2,4}', n)), key=lambda x: (-len(x), x))
    return names, mention


def load_variants():
    variants = {}
    if not VARIANTS.exists():
        return variants
    for line in VARIANTS.read_text(encoding='utf-8').split('\n'):
        if not line.strip() or line.startswith('#'):
            continue
        canon, *rest = line.split('\t')
        if canon == 'canon' or len(canon) != 1:
            continue
        for form in rest:
            form = form.strip()
            if len(form) == 1:
                variants[form] = canon
    return variants


def date_fields(year, date):
    y = int(year) if year and year.isdigit() else None
    if not y:
        return None, '原書未載年份'
    mm = re.match(r'^(\d{1,2})月(?:(\d{1,2})日)?', date or '')
    if mm:
        mo = int(mm.group(1))
        if mm.group(2):
            d = int(mm.group(2))
            return f'{y}-{mo:02d}-{d:02d}', f'{y} 年 {mo} 月 {d} 日'
        return f'{y}-{mo:02d}', f'{y} 年 {mo} 月' + (date[mm.end():] or '')
    return str(y), f'{y} 年' + (f'（{date}）' if date else '')


def to_public(paras):
    """內部段落 → {t, ann}；位置轉 UTF-16。人名在此比對（最後的文字上）。"""
    pub = []
    for o in paras:
        t = o['t']
        ann = [dict(type='pageBreak', start=u16(t, a), end=u16(t, a), page=b) for a, b in o.get('breaks', [])]
        ann += [dict(type='noteRef', start=u16(t, a), end=u16(t, a), note=b) for a, b in o.get('marks', [])]
        if o.get('attach'):
            ann.append(dict(type='attachmentHeading', start=0, end=u16(t, len(t)), id=o['attach']))
        for a, b, nm in o.get('people', []):
            x = dict(type='person', start=u16(t, a), end=u16(t, b), id=nm)
            if nm in AMBIGUOUS:
                x['ambiguous'] = True
            ann.append(x)
        ann.sort(key=lambda x: (x['start'], x['end']))
        d = {'t': t}
        if o.get('lang'):
            d['lang'] = o['lang']
        if ann:
            d['ann'] = ann
        pub.append(d)
    return pub


def assign_attachments(paras, atts, stats):
    """附件題段對附件函號：段數與附件數相等者依序配；否則依標記（附一、附（一））配。"""
    heads = [i for i, o in enumerate(paras) if T.ATTACH_HEAD.match(o['t'])]
    if not atts:
        return
    if len(heads) == len(atts):
        for i, a in zip(heads, atts):
            paras[i]['attach'] = a['id']
        stats['attach_assigned'] += len(atts)
        return
    def key(s):
        return re.sub(r'[（()）：:\s]', '', s)
    bymark = {key(a['marker'] or '附'): a['id'] for a in atts}
    hit = 0
    for i in heads:
        k = key(T.ATTACH_HEAD.match(paras[i]['t']).group(0))
        if k in bymark:
            paras[i]['attach'] = bymark.pop(k)
            hit += 1
    stats['attach_assigned'] += hit
    stats['attach_unassigned'] += len(atts) - hit


def build(seg_cache=None):
    m = load_holdings_module()
    book_page_of = page_mapper()
    letters = tsv(MAT / 'letters.tsv')
    hold = {r['id']: r for r in tsv(MAT / 'holdings.tsv')}
    rel_rows = tsv(MAT / 'relations.tsv')
    rel = {r['id']: r for r in rel_rows}
    zrel = {r['id']: r for r in tsv(MAT / 'zhu-relations.tsv')}
    names, mention_names = name_inventory(rel_rows)
    stats = collections.Counter()
    notes = collections.defaultdict(list)
    fn_rows = collections.defaultdict(list)   # 函號 → [(卷, pdf 頁, 頁內序, 本函 editorNotes 序)]
    page_ord = collections.Counter()
    for r in tsv(MAT / 'editor-notes.tsv', raw=True):
        if r['kind'] not in ('source', 'footnote'):
            continue   # inline、supplied 在正文裡，不另列
        d = dict(kind=r['kind'], marker=r['marker'],
                 page=book_page_of(int(r['volume']), int(r['pdf_page'])),
                 text=apply_glyph_fixes(r['volume'], r['pdf_page'], 'note', r['text'], stats))
        if r['kind'] == 'footnote':
            page_ord[(r['volume'], r['pdf_page'])] += 1
            fn_rows[r['id']].append((int(r['pdf_page']), page_ord[(r['volume'], r['pdf_page'])], len(notes[r['id']])))
            d['n'] = len(fn_rows[r['id']])
        notes[r['id']].append(d)

    atts_of = collections.defaultdict(list)
    for r in letters:
        if r['seq'] != '0':
            atts_of[r['no']].append(r)

    index, shards, records = [], {1: {}, 2: {}, 3: {}}, []
    sample = []
    attach_text = {}
    for v in (1, 2, 3):
        lv = [r for r in letters if r['volume'] == str(v)]
        seg = seg_cache[v] if seg_cache else m.segment(v, lv)
        G = page_geometry(m, v)
        for r in lv:
            lid = r['id']
            h, rl, z = hold.get(lid, {}), rel.get(lid, {}), zrel.get(lid, {})
            entry = dict(
                id=lid, no=int(r['no']), seq=int(r['seq']), volume=v, page=int(r['book_page']),
                year=r['year'] or None, heading=r['heading'] or r['toc_text'], marker=r['marker'] or None,
                form=r['form'] or None, date=r['date_printed'] or None,
                senders=rl.get('senders') or None, act=rl.get('act') or None, recipients=rl.get('recipients') or None,
                holding=dict(kind=h.get('kind') or 'none', id=h.get('holding') or None, oldId=h.get('old_id') or None),
                zhu=None, status='none', incipit=None, notes=len(notes.get(lid, [])),
            )
            if z:
                entry['zhu'] = dict(role=z['zhu_role'],
                                    replyTo=z['reply_to'] or None, forwarded=z['forwarded'] or None,
                                    encloses=z['encloses'] or None)
            roles = collections.OrderedDict()
            for f, role in (('senders', 'sender'), ('recipients', 'recipient')):
                for n in split_names(rl.get(f)):
                    if is_person(n):
                        roles.setdefault(n, [])
                        if role not in roles[n]:
                            roles[n].append(role)
            paras, english = [], False
            if r['seq'] == '0':
                fidx = [i for i, n in enumerate(notes.get(lid, [])) if n['kind'] == 'footnote']
                vt = verified_body(r['no'], fidx)
                s = seg.get(int(r['no']))
                if vt:
                    paras, entry['status'] = vt, 'verified'
                elif s and s['body']:
                    fbp = collections.defaultdict(list)
                    for pdf, o, k in fn_rows.get(lid, []):
                        fbp[pdf].append((o, k))
                    paras, english = draft_body(m, v, s['body'], book_page_of, G, fbp, stats, sample)
                    entry['status'] = 'draft'
                assign_attachments(paras, atts_of.get(r['no'], []), stats)
                # 人名
                for o in paras:
                    o['people'] = T.find_people(o['t'], mention_names)
                    for _, _, nm in o['people']:
                        roles.setdefault(nm, [])
                        if 'mentioned' not in roles[nm]:
                            roles[nm].append('mentioned')
                        stats['person_spans'] += 1
                        if nm in AMBIGUOUS:
                            stats[f'person_ambiguous_{nm}'] += 1
                # 正文分節：本函（第一個附件題之前）與各附件
                cut = [i for i, o in enumerate(paras) if o.get('attach')] + [len(paras)]
                main = paras[:cut[0]]
                for a, b in zip(cut, cut[1:]):
                    attach_text[paras[a]['attach']] = paras[a:b]
                if paras:
                    first = (main or paras)[0]
                    english = bool(first.get('lang')) or (english and T.is_english(first['t']))
                    entry['incipit'] = T.incipit([o['t'] for o in main] or [paras[0]['t']], english)
                    if english:
                        entry['lang'] = 'en'
                    shards[v][lid] = dict(body=to_public(paras), editorNotes=notes.get(lid, []),
                                          siteNotes=site_notes(r['no']))
                    entry['siteNotes'] = len(shards[v][lid]['siteNotes'])
                text = '\n'.join(o['t'] for o in (main if len(cut) > 1 else paras))
            else:
                entry['status'] = 'attached'   # 附件正文在本函正文之內
                sec = attach_text.get(lid)
                if sec:
                    head = T.ATTACH_HEAD.sub('', sec[0]['t']).strip()
                    entry['incipit'] = head or entry['heading']
                    for o in sec:
                        for _, _, nm in o.get('people', []):
                            roles.setdefault(nm, [])
                            if 'mentioned' not in roles[nm]:
                                roles[nm].append('mentioned')
                    text = '\n'.join(o['t'] for o in sec)
                else:
                    entry['incipit'] = entry['heading']
                    stats['attach_incipit_from_heading'] += 1
                    text = ''
                if notes.get(lid):
                    shards[v][lid] = dict(body=[], editorNotes=notes[lid], siteNotes=[])
            entry['people'] = [dict(id=n, roles=rs, **({'ambiguous': True} if n in AMBIGUOUS else {}))
                               for n, rs in roles.items()]
            stats[entry['status']] += 1
            index.append(entry)
            iso, label = date_fields(entry['year'], entry['date'])
            records.append(dict(
                id=f'fu-{lid}', letterId=lid, type='letter', sourceType='letter', collection='fu-sinian-yizha',
                review=entry['status'] if entry['status'] != 'attached' else 'draft',
                status=STATUS_LABEL[entry['status']],
                title=entry['heading'] + (f'（{entry["form"]}）' if entry['form'] else ''),
                dateIso=iso, dateLabel=label, volume=v, bookPages=str(entry['page']),
                senders=entry['senders'], recipients=entry['recipients'],
                zhu=entry['zhu']['role'] if entry['zhu'] else None,
                textIn=None if text or entry['seq'] == 0 else f'fu-{r["no"]}',
                text=text,
            ))
    OUT.mkdir(parents=True, exist_ok=True)
    doc = dict(source=SOURCE, status=STATUS, annTypes=sorted(ANN_TYPES), count=len(index), letters=index)
    (OUT / 'index.json').write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    for v, sh in shards.items():
        (OUT / f'v{v}.json').write_text(json.dumps(sh, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    corpus = dict(schemaVersion=1, collection='fu-sinian-yizha', sourceType='letter',
                  note='《傅斯年遺札》函電全文檢索語料，一函（含附件）一筆。正文照原書字形，異體字折合在讀取端用 variants 做。',
                  variants=load_variants(),
                  stats=dict(records=len(records), chars=sum(len(x['text']) for x in records)),
                  records=records)
    (OUT / 'search.json').write_text(json.dumps(corpus, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f'函目 {len(index)} 列；檢索 {len(records)} 筆、{corpus["stats"]["chars"]:,} 字；人名表 {len(names)}（正文比對用 {len(mention_names)}）')
    for k in sorted(stats):
        print(f'  {k}: {stats[k]}')
    if os.environ.get('FU_SAMPLE_OUT'):
        Path(os.environ['FU_SAMPLE_OUT']).write_text(json.dumps(sample, ensure_ascii=False, indent=0), encoding='utf-8')
    check()


# ---------- 檢查 ----------
def utf16_slice(s, a, b):
    e = s.encode('utf-16-le')
    return e[2 * a:2 * b].decode('utf-16-le', errors='strict')


def check_para(lid, i, para, n_notes, people_ids, errs):
    t = para.get('t')
    if not isinstance(t, str):
        errs.append(f'#{lid} 段 {i} 無 t')
        return
    if set(para) - {'t', 'ann', 'lang'} or para.get('lang', 'en') != 'en':
        errs.append(f'#{lid} 段 {i} 有未登記欄位或 lang 值 {sorted(set(para) - {"t", "ann"})}')
    L = len(t.encode('utf-16-le')) // 2
    for a in para.get('ann', []):
        ty = a.get('type')
        if ty not in ANN_TYPES:
            errs.append(f'#{lid} 段 {i} 標註型別 {ty} 未登記')
            continue
        s, e = a.get('start'), a.get('end')
        if not (isinstance(s, int) and isinstance(e, int) and 0 <= s <= e <= L):
            errs.append(f'#{lid} 段 {i} {ty} 區間 {s}–{e} 越界（段長 {L}）')
            continue
        for k, types in ANN_TYPES[ty].items():
            if k not in a or not isinstance(a[k], types):
                errs.append(f'#{lid} 段 {i} {ty} 缺屬性 {k} 或型別不符')
        try:
            utf16_slice(t, 0, s), utf16_slice(t, 0, e)
        except UnicodeDecodeError:
            errs.append(f'#{lid} 段 {i} {ty} 位置落在代理對中間')
            continue
        if ty in ('pageBreak', 'noteRef') and s != e:
            errs.append(f'#{lid} 段 {i} {ty} 應為零寬')
        if ty == 'noteRef' and not (0 <= a.get('note', -1) < n_notes):
            errs.append(f'#{lid} 段 {i} noteRef 指向不存在的編按 {a.get("note")}')
        if ty == 'person':
            if utf16_slice(t, s, e) != a.get('id'):
                errs.append(f'#{lid} 段 {i} person 區間文字「{utf16_slice(t, s, e)}」≠ id「{a.get("id")}」')
            if a.get('id') not in people_ids:
                errs.append(f'#{lid} 段 {i} person {a.get("id")} 不在函目 people')
        if ty == 'attachmentHeading' and not (s == 0 and e == L):
            errs.append(f'#{lid} 段 {i} attachmentHeading 應涵蓋全段')


def check(out_dir=None, quiet=False):
    out_dir = Path(out_dir) if out_dir else OUT
    errs = []
    idx_p = out_dir / 'index.json'
    paths = [idx_p] + [out_dir / f'v{v}.json' for v in (1, 2, 3)] + [out_dir / 'search.json']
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
    if errs:
        return report(errs, quiet)
    doc = json.loads(idx_p.read_text(encoding='utf-8'))
    n_letters = sum(1 for _ in open(MAT / 'letters.tsv', encoding='utf-8')) - 1
    if doc['count'] != n_letters or len(doc['letters']) != n_letters:
        errs.append(f'函目列數 {len(doc["letters"])} 與 letters.tsv {n_letters} 不符')
    if sorted(doc.get('annTypes', [])) != sorted(ANN_TYPES):
        errs.append('index.json annTypes 與 ANN_TYPES 不符')
    ids = [e['id'] for e in doc['letters']]
    if len(set(ids)) != len(ids):
        errs.append('函目 id 重複')
    bodies = {}
    for v in (1, 2, 3):
        bodies.update(json.loads((out_dir / f'v{v}.json').read_text(encoding='utf-8')))
    apos = 0
    unbal = 0
    H = '一-鿿'
    for e in doc['letters']:
        lid = e['id']
        if e['status'] in ('draft', 'verified') and not bodies.get(lid, {}).get('body'):
            errs.append(f'#{lid} 標有正文而分卷檔無正文')
        if e['status'] not in STATUS:
            errs.append(f'#{lid} 狀態 {e["status"]} 不在封閉集合')
        if e['status'] != 'none' and not (isinstance(e.get('incipit'), str) and e['incipit'].strip()):
            errs.append(f'#{lid} 無 incipit')
        ppl = e.get('people')
        if not isinstance(ppl, list):
            errs.append(f'#{lid} 無 people')
            ppl = []
        pids = set()
        for x in ppl:
            if not (isinstance(x, dict) and isinstance(x.get('id'), str) and x['id']
                    and isinstance(x.get('roles'), list) and x['roles']
                    and set(x['roles']) <= {'sender', 'recipient', 'mentioned'}
                    and set(x) <= {'id', 'roles', 'ambiguous'}):
                errs.append(f'#{lid} people 項結構不符：{x}')
            else:
                pids.add(x['id'])
        b = bodies.get(lid)
        if b:
            for i, para in enumerate(b['body']):
                check_para(lid, i, para, len(b['editorNotes']), pids, errs)
            if e.get('lang') != 'en':
                txt = ''.join(p['t'] for p in b['body'] if p.get('lang') != 'en')
                apos += len(re.findall(rf"(?<=[{H}])'|'(?=[{H}])", txt))
                if not all(T.balanced([txt], a, z) for a, z in ('「」', '『』')):
                    unbal += 1
    if apos > LIMITS['apos_cjk']:
        errs.append(f'漢字旁殘留半形「\'」{apos} 處，超過上限 {LIMITS["apos_cjk"]}')
    if unbal > LIMITS['quote_unbalanced_letters']:
        errs.append(f'引號不成對的函 {unbal}，超過上限 {LIMITS["quote_unbalanced_letters"]}')
    alltext = '\n'.join(p['t'] for b in bodies.values() for p in b['body']) + '\n'.join(
        n['text'] for b in bodies.values() for n in b['editorNotes'])
    for r in GLYPH_FIXES:
        if r['wrong'] in alltext or r['right'] not in alltext:
            errs.append(f'glyph-fixes 卷 {r["volume"]} PDF {r["pdf_page"]}「{r["wrong"]}」→「{r["right"]}」未套上')
    if not any(e['status'] == 'verified' for e in doc['letters']):
        errs.append('無任何校訂稿（#681 應為 verified）')
    # 檢索語料
    sp = out_dir / 'search.json'
    corpus = json.loads(sp.read_text(encoding='utf-8'))
    recs = corpus.get('records', [])
    rids = [r.get('letterId') for r in recs]
    if rids != ids:
        errs.append(f'search.json 與函目不一一對應（{len(rids)} 筆 對 {len(ids)} 列，或次序不同）')
    if len({r.get('id') for r in recs}) != len(recs):
        errs.append('search.json id 重複')
    if corpus.get('stats', {}).get('records') != len(recs):
        errs.append('search.json stats.records 與筆數不符')
    if not corpus.get('variants'):
        errs.append('search.json 無 variants')
    need = {'id', 'letterId', 'type', 'sourceType', 'collection', 'review', 'status', 'title', 'dateIso',
            'dateLabel', 'volume', 'bookPages', 'senders', 'recipients', 'zhu', 'textIn', 'text'}
    st = {e['id']: e['status'] for e in doc['letters']}
    for r in recs:
        if set(r) != need:
            errs.append(f'{r.get("id")} 欄位不符：多 {sorted(set(r) - need)} 缺 {sorted(need - set(r))}')
            continue
        if r['sourceType'] != 'letter' or r['type'] != 'letter' or r['collection'] != 'fu-sinian-yizha':
            errs.append(f'{r["id"]} sourceType／collection 不符')
        if r['id'] != f'fu-{r["letterId"]}':
            errs.append(f'{r["id"]} id 與 letterId 不符')
        if st.get(r['letterId']) in ('draft', 'verified') and not r['text']:
            errs.append(f'{r["id"]} 有正文而檢索無全文')
    return report(errs, quiet, apos=apos, unbal=unbal)


def report(errs, quiet, **info):
    if quiet:
        return errs
    for e in errs[:30]:
        print('✗', e)
    if errs:
        print(f'build-fu-yizha-public --check：{len(errs)} 項錯')
        sys.exit(1)
    print(f'build-fu-yizha-public --check：通過（漢字旁殘留「\'」{info.get("apos")}、引號不成對的函 {info.get("unbal")}）')
    return errs


if __name__ == '__main__':
    if '--check' in sys.argv:
        extra = [a for a in sys.argv[1:] if a != '--check']
        check(extra[0] if extra else None)
    else:
        build()
