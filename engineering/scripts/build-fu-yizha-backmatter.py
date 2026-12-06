#!/usr/bin/python3
"""《傅斯年遺札》第 3 卷書末兩表結構化：〈書信關係人名稱對照表〉（書頁 1877–1894）與〈收（發）信方及書信編號索引〉（書頁 1895–1908）。

讀：vision/v3.boxes.tsv（Vision 行框，不進版控）、text-layer/v3.txt（Acrobat 文字層，不進版控）、
    relations.tsv（索引函號的第三票）、backmatter-decisions.tsv（看頁圖裁定，人工）。
產：data/materials/fu-sinian-yizha/backmatter-names.tsv，一款目一列。

讀法：款目的切分只取 Vision 的幾何（每欄依行首 x0；比同欄附近行的行首多縮進約 0.012 以上者為上一款目的接續行），
文字層只當逐款目的字形一票：把該頁文字層依欄拆成字串流，與 Vision 款目串逐字對齊，取對到的那一段。
兩票正規化後相同者 support=VT；文字層的固定誤讀依 T_RULES 換算後相同者 VR；索引函號兩票不同而 relations.tsv
該函收發方有此名者取該號，support=R；其餘看頁圖裁定，登在 backmatter-decisions.tsv，support=C。

用法：
  build-fu-yizha-backmatter.py            重建
  build-fu-yizha-backmatter.py --pending  列出尚待看圖的款目（兩票不同且未裁定）
  build-fu-yizha-backmatter.py --crop DIR 把待看圖款目以 600 dpi 裁圖存到 DIR
  build-fu-yizha-backmatter.py --check    只讀 backmatter-names.tsv，核欄位、函號範圍、＊與索引互見（接 validate）
"""
import csv, difflib, re, subprocess, sys, collections
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
MAT = REPO / 'data/materials/fu-sinian-yizha'
OUT = MAT / 'backmatter-names.tsv'
DEC = MAT / 'backmatter-decisions.tsv'
PDF3 = REPO / 'data/raw/books/fu-sinian-yizha-2011/傅斯年遺札-第3卷-2011.pdf'
TAB = range(770, 788)   # 對照表 PDF 頁
IDX = range(788, 802)   # 索引 PDF 頁
OFFSET = -1107          # 第 3 卷 PDF 715–801 的書頁位移（page-map.tsv）
LAT = re.compile(r'[A-Za-z]')
FIELDS = ['table', 'seq', 'pdf_page', 'book_page', 'group', 'entry', 'forms', 'see', 'star', 'letters', 'support', 'basis']

# 文字層的固定誤讀（2026-12-06 對頁圖核過各一例：PDF 771「不厂」、773「援菴」、771「【四畫】」）
T_RULES = [('「', '厂'), ('罨', '菴'), ('晝', '畫'), ('戯', '畫'), ('棗', '畫'), ('硏', '研')]
# Vision 在「見」旁讀出的雜點
V_NOISE = re.compile(r'(?<=見)[\s,，、」1.。]*[」1JiyI,，、.。](?=\s*[\u4e00-\u9fff])|(?<=[\u4e00-\u9fff])[\s,，」1JiyI.。]+(?=見)')


def tsv(p):
    return list(csv.DictReader((l for l in open(p, encoding='utf-8') if not l.startswith('#')),
                               delimiter='\t', quoting=csv.QUOTE_NONE))


# ---------- Vision：幾何切款目 ----------
def vision_rows():
    boxes = collections.defaultdict(list)
    for r in tsv(MAT / 'vision/v3.boxes.tsv'):
        p = int(r['pdf_page'])
        if p not in TAB and p not in IDX:
            continue
        y0, y1, x0, x1 = float(r['y0']), float(r['y1']), float(r['x0']), float(r['x1'])
        if y0 < 0.11 or y0 > 0.92:
            continue
        boxes[p].append((x0, (y0 + y1) / 2, r['text'].strip(), (x0, y0, x1, y1)))
    out = {}
    for p, bs in boxes.items():
        lines = []
        for c, col in enumerate(([b for b in bs if b[0] < 0.45], [b for b in bs if b[0] >= 0.45])):
            col.sort(key=lambda b: b[1])
            grp = []
            for b in col:
                if grp and abs(b[1] - sum(x[1] for x in grp[-1]) / len(grp[-1])) < 0.011:
                    grp[-1].append(b)
                else:
                    grp.append([b])
            for g in grp:
                g.sort()
                txt = ''
                for b in g:
                    t = b[2]
                    if txt and (LAT.search(txt[-1]) or LAT.search(t[:1])):
                        txt += ' '
                    txt += t
                bbox = (min(b[3][0] for b in g), min(b[3][1] for b in g), max(b[3][2] for b in g), max(b[3][3] for b in g))
                lines.append(dict(page=p, col=c, x0=g[0][0], y=g[0][1], text=txt, bbox=bbox))
        out[p] = lines
    return out


def is_head(t):
    return bool(re.fullmatch(r'\W?【[^】]{1,8}】\W?', t.replace(' ', '')))


def clean(t):
    t = t.replace('＊', '*').replace('，', ',').strip()
    t = re.sub(r'^[•·。：:]+|[•·]+$', '', t).strip()
    return t


def split_entries(rows, pages):
    """依縮進切款目。回傳 [{page, kind: head|e, text, lines:[row]}]。"""
    out = []
    for p in pages:
        lines = rows.get(p, [])
        for c in (0, 1):
            col = [l for l in lines if l['col'] == c]
            for l in col:
                t = clean(l['text'])
                if not t or re.search(r'書信關係人名稱對照表|收（發）信方及書信編號索引', t):
                    continue
                if is_head(t):
                    out.append(dict(page=p, kind='head', text=re.sub(r'[^【】一-鿿]', '', t), lines=[l]))
                    continue
                near = [m['x0'] for m in col if abs(m['y'] - l['y']) < 0.12 and not is_head(clean(m['text']))]
                base = min(near) if near else l['x0']
                cont = l['x0'] - base > 0.012
                if pages[0] in IDX:
                    cont = bool(re.match(r'[\d,，]', t)) or (cont and not re.search(r'\d', t)
                                                             and out and out[-1]['kind'] == 'e'
                                                             and not re.search(r'\d', out[-1]['text']))
                    m = re.match(r'^(.+?)（續）\s*(.*)$', t)
                    if m and out and out[-1]['kind'] == 'e' and out[-1]['text'].startswith(m.group(1)):
                        out[-1]['text'] += ', ' + m.group(2)
                        out[-1]['lines'].append(l)
                        continue
                if cont and out and out[-1]['kind'] == 'e':
                    prev = out[-1]['text']
                    sep = ' ' if (LAT.search(prev[-1:]) and LAT.search(t[:1])) or re.match(r'\d', t) else ''
                    out[-1]['text'] = prev + sep + t
                    out[-1]['lines'].append(l)
                else:
                    out.append(dict(page=p, kind='e', text=t, lines=[l]))
    return out


# ---------- 文字層：逐欄字串流 ----------
def text_streams():
    pages = open(MAT / 'text-layer/v3.txt', encoding='utf-8').read().split('\f')
    out = {}
    for p in list(TAB) + list(IDX):
        body = [l for l in pages[p - 1].split('\n') if l.strip()]
        body = [l for l in body if not re.search(r'傅斯年遺札|書信關係人名稱對照表|收（發）信方及書信編號索引', l)]
        body = [l for l in body if not re.fullmatch(r'\s*[-~—]\s*\d{4}\s*[-~—|]?\s*', l)]
        starts = collections.Counter(m.end() for l in body for m in re.finditer(r'\s{3,}(?=\S)', l) if m.end() > 12)
        cut = starts.most_common(1)[0][0] if starts else 10 ** 6
        left, right = [], []
        for l in body:
            sp = next((m.end() for m in re.finditer(r'\s{3,}(?=\S)', l) if m.end() > 12 and abs(m.end() - cut) <= 12), None)
            if sp is None and len(l) - len(l.lstrip()) >= cut - 12:
                right.append(l.strip())
            elif sp is None:
                left.append(l.strip())
            else:
                left.append(l[:sp].strip())
                right.append(l[sp:].strip())
        out[p] = ['\n'.join(left), '\n'.join(right)]
    return out


def norm(s, side):
    s = s.replace('＊', '*').replace('，', ',').replace('，', ',')
    if side == 'V':
        s = V_NOISE.sub('', s)
    s = re.sub(r'[\s•·：:。]', '', s)
    s = s.replace(',', ',')
    return s


def t_rules(s):
    for a, b in T_RULES:
        s = s.replace(a, b)
    return s


def align_text(entries, streams):
    """每個 Vision 款目在同頁文字層字串流裡對到的那一段（正規化後）。"""
    by_page = collections.defaultdict(list)
    for e in entries:
        if e['kind'] == 'e':
            by_page[e['page']].append(e)
    for p, es in by_page.items():
        tstream = norm('\n'.join(streams[p]), 'T')
        vparts, spans = [], []
        pos = 0
        for e in es:
            k = norm(e['text'], 'V')
            spans.append((pos, pos + len(k)))
            vparts.append(k)
            pos += len(k)
        vstream = ''.join(vparts)
        sm = difflib.SequenceMatcher(None, vstream, tstream, autojunk=False)
        mp = {}
        for a, b, n in sm.get_matching_blocks():
            for k in range(n):
                mp[a + k] = b + k
        for e, (a, b) in zip(es, spans):
            hits = [mp[i] for i in range(a, b) if i in mp]
            if not hits:
                e['t'] = ''
                continue
            # 對到的範圍向兩端延伸到前後款目對到處之間
            lo, hi = min(hits), max(hits) + 1
            prev_hi = max((mp[i] for i in range(0, a) if i in mp), default=-1) + 1
            next_lo = min((mp[i] for i in range(b, len(vstream)) if i in mp), default=len(tstream))
            if a in mp:
                lo = mp[a]
            else:
                lo = prev_hi
            if (b - 1) in mp:
                hi = mp[b - 1] + 1
            else:
                hi = next_lo
            e['t'] = tstream[lo:hi]


# ---------- 款目欄位 ----------
def parse_tab(text):
    """「孑公、孑民、孑師見蔡元培*」→ forms, see, star。外文款目「Roosevelt 見 羅家倫*」同。"""
    m = re.match(r'^(.*?)\s*見\s*(.+)$', text)
    if not m:
        return None
    forms, see = m.group(1).strip(), m.group(2).strip()
    star = see.endswith('*')
    see = see.rstrip('*').strip()
    return [f.strip() for f in re.split(r'\s*、\s*', forms) if f.strip()], see, star


def parse_idx(text):
    m = re.match(r'^(.*?)\s*(\d[\d\s,]*)$', text)
    if not m:
        return text.strip(), []
    return m.group(1).strip().rstrip(','), [int(x) for x in re.findall(r'\d+', m.group(2))]


def load_decisions():
    if not DEC.exists():
        return {}
    return {(int(r['pdf_page']), r['vision']): r for r in tsv(DEC)}


def relation_names():
    rel = {}
    for r in tsv(MAT / 'relations.tsv'):
        if '-' in r['id']:
            continue
        rel[int(r['id'])] = r['senders'] + '、' + r['recipients']
    return rel


def resolve(entries, table, dec, rel):
    rows, pending = [], []
    group = ''
    seq = 0
    for e in entries:
        if e['kind'] == 'head':
            group = e['text'].strip('【】')
            continue
        v = norm(e['text'], 'V')
        t = e.get('t', '')
        tr = t_rules(t)
        d = dec.get((e['page'], v))
        if d:
            reading, support, basis = d['reading'], 'C', d['basis']
        elif v == t:
            reading, support, basis = e['text'], 'VT', ''
        elif v == tr:
            reading, support, basis = e['text'], 'VR', '文字層固定誤讀換算後與 Vision 同'
        else:
            reading, support, basis = None, '', ''
            if table == 'idx':
                nv, lv = parse_idx(v)
                nt, lt = parse_idx(tr)
                if nv == nt and lv != lt and len(lv) == len(lt):
                    pick = []
                    ok = True
                    for a, b in zip(lv, lt):
                        if a == b:
                            pick.append(a)
                            continue
                        ga, gb = nv in rel.get(a, ''), nv in rel.get(b, '')
                        if ga and not gb:
                            pick.append(a)
                        elif gb and not ga:
                            pick.append(b)
                        else:
                            ok = False
                    if ok:
                        reading = nv + ' ' + ', '.join(map(str, pick))
                        support, basis = 'R', '兩票函號不同，取 relations.tsv 該函收發方有此名者'
            if reading is None:
                pending.append(dict(page=e['page'], vision=v, text=t, tr=tr, raw=e['text'], lines=e['lines']))
                reading, support = e['text'], '?'
        if reading == 'DROP':
            continue
        for part in reading.split('｜'):
            row = make_row(table, part, e, group, support, basis, pending, v, t, tr)
            row['_e'] = e
            seq += 1
            row['seq'] = seq
            rows.append(row)
    return rows, pending


def make_row(table, reading, e, group, support, basis, pending, v, t, tr):
    if True:
        row = dict(table='對照表' if table == 'tab' else '索引', seq=0, pdf_page=e['page'],
                   book_page=e['page'] - OFFSET, group=group, support=support, basis=basis)
        if table == 'tab':
            pr = parse_tab(norm_reading(reading))
            if not pr:
                row.update(entry=norm_reading(reading), forms='', see='', star='', letters='')
                if support != '?':
                    pending.append(dict(page=e['page'], vision=v, text=t, tr=tr, raw=e['text'], lines=e['lines'], why='無「見」'))
                    row['support'] = '?'
            else:
                forms, see, star = pr
                row.update(entry=norm_reading(reading), forms='、'.join(forms), see=see, star='1' if star else '0', letters='')
        else:
            name, nums = parse_idx(norm_reading(reading))
            row.update(entry=name, forms='', see='', star='', letters=','.join(map(str, nums)))
        return row


def norm_reading(s):
    s = V_NOISE.sub('', s.replace('＊', '*'))
    s = re.sub(r'[：:•。·]', '', s)
    s = re.sub(r'\s*見\s*', ' 見 ', s) if LAT.search(s) else re.sub(r'\s*見\s*', '見', s)
    s = re.sub(r'\s*\*', '*', s)
    s = re.sub(r'\s*,\s*', ', ', s) if re.search(r'\d', s) else s
    s = re.sub(r'(?<=[一-鿿])\s+(?=[一-鿿])', '', s)
    s = re.sub(r'(?<=[一-鿿])\s+(?=\d)', ' ', s)
    s = re.sub(r'(?<=[一-鿿])(?=\d)', ' ', s)
    return s.strip()


def build(mode='build', crop_dir=None):
    V = vision_rows()
    S = text_streams()
    dec = load_decisions()
    rel = relation_names()
    all_rows, all_pending = [], []
    for table, pages in (('tab', TAB), ('idx', IDX)):
        es = split_entries(V, pages)
        if table == 'tab':
            i = next(i for i, e in enumerate(es) if e['kind'] == 'head')
            es = es[i:]   # 凡例與例句不收
        align_text(es, S)
        rows, pending = resolve(es, table, dec, rel)
        all_rows += rows
        all_pending += pending
    all_rows_entries = [(r, r.pop('_e')) for r in all_rows]
    if mode == 'pending':
        for x in all_pending:
            print(f"{x['page']}\tV:{x['vision']}\tT:{x['tr']}\t{x.get('why', '')}")
        print(f'待看圖 {len(all_pending)}', file=sys.stderr)
        return
    if mode == 'crop':
        # 第 3 卷書末為對開掃描：偶數頁 CropBox 在 MediaBox 右半，pdftoppm 的 -x 以 MediaBox 計，要加 CropBox 左緣
        Path(crop_dir).mkdir(parents=True, exist_ok=True)
        targets = [x for x in all_pending]
        for x in all_rows_entries:
            if x[0]['support'] == 'C':
                targets.append(dict(page=x[1]['page'], vision=x[0]['entry'], tr='', lines=x[1]['lines']))
        for n, x in enumerate(targets):
            info = subprocess.run(['pdfinfo', '-box', '-f', str(x['page']), '-l', str(x['page']), str(PDF3)],
                                  capture_output=True, text=True).stdout
            cb = [float(v) for v in re.search(r'CropBox:\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)', info).groups()]
            pw, ph = (cb[2] - cb[0]) * 600 / 72, (cb[3] - cb[1]) * 600 / 72
            ox = cb[0] * 600 / 72
            x0 = min(l['bbox'][0] for l in x['lines']) - 0.02
            y0 = min(l['bbox'][1] for l in x['lines']) - 0.01
            x1 = max(l['bbox'][2] for l in x['lines']) + 0.02
            y1 = max(l['bbox'][3] for l in x['lines']) + 0.01
            out = Path(crop_dir) / f'{n:03d}-p{x["page"]}'
            subprocess.run(['pdftoppm', '-r', '600', '-f', str(x['page']), '-l', str(x['page']), '-singlefile', '-png',
                            '-x', str(int(ox + x0 * pw)), '-y', str(int(y0 * ph)), '-W', str(int((x1 - x0) * pw)),
                            '-H', str(int((y1 - y0) * ph)), str(PDF3), str(out)], check=True)
            print(f'{out}.png\t{x["page"]}\t{x["vision"]}')
        return
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        f.write('# 《傅斯年遺札》第 3 卷書末兩表，一款目一列。由 engineering/scripts/build-fu-yizha-backmatter.py 產生，不手改；看圖裁定改 backmatter-decisions.tsv。\n')
        w = csv.DictWriter(f, FIELDS, delimiter='\t', quoting=csv.QUOTE_NONE, lineterminator='\n')
        w.writeheader()
        for r in all_rows:
            w.writerow(r)
    c = collections.Counter((r['table'], r['support']) for r in all_rows)
    print(f'款目 {len(all_rows)}：' + '，'.join(f'{a}{b} {n}' for (a, b), n in sorted(c.items())))
    print(f'待看圖 {len(all_pending)}')
    check()


# 標＊而索引款目寫法不同或無款目者（2026-12-06 對頁圖核過）：對照表參照對象 → 索引款目（None 為索引無此款目）
STAR_ALIAS = {
    '曾廣珊': None,                                     # PDF 796 索引「曾昭燏」「曾養甫」之間無此款目
    'Dorothy Mary Moyle Needham': 'Needham, Dorothy M.',
    'Gustaf VI Adolf of Sweden': 'Adolph, Gustaf VI',
    'Gustaf VIAdolf of Sweden': 'Adolph, Gustaf VI',
    'Klas Bernhard Johannes Karlgren': 'Karlgren, Bernhard',
    'Sergei Grigorievich Elisséeff': 'Elisséeff, Serge',
}


def name_key(s):
    """索引的外文名作「姓, 名」，對照表作「名 姓」：比對時一律轉成後者並去空白與句點。"""
    m = re.fullmatch(r'([^,，]+?)\s*[,，]\s*([A-Za-z].*)', s) if LAT.search(s) else None
    if m:
        s = m.group(2) + ' ' + m.group(1)
    return re.sub(r'[\s.]', '', s).lower()


def check(quiet=False):
    errs = []
    rows = [r for r in csv.DictReader((l for l in open(OUT, encoding='utf-8') if not l.startswith('#')),
                                      delimiter='\t', quoting=csv.QUOTE_NONE)]
    if not rows or list(rows[0]) != FIELDS:
        errs.append('欄位不符')
    tab = [r for r in rows if r['table'] == '對照表']
    idx = [r for r in rows if r['table'] == '索引']
    if len(tab) < 600 or len(idx) < 400:
        errs.append(f'列數過少：對照表 {len(tab)}、索引 {len(idx)}')
    idx_names = {name_key(r['entry']) for r in idx}
    for r in rows:
        if r['support'] not in ('VT', 'VR', 'R', 'C'):
            errs.append(f'{r["table"]} {r["seq"]}「{r["entry"]}」support={r["support"]}（未裁定）')
        if r['support'] in ('R', 'C') and not r['basis']:
            errs.append(f'{r["table"]} {r["seq"]} 缺 basis')
        if not (1877 <= int(r['book_page']) <= 1908):
            errs.append(f'{r["table"]} {r["seq"]} 書頁越界')
    for r in tab:
        if not r['forms'] or not r['see'] or r['star'] not in ('0', '1'):
            errs.append(f'對照表 {r["seq"]}「{r["entry"]}」forms／see／star 不全')
        elif r['star'] == '1' and r['see'] in STAR_ALIAS:
            if STAR_ALIAS[r['see']] and name_key(STAR_ALIAS[r['see']]) not in idx_names:
                errs.append(f'對照表 {r["seq"]} STAR_ALIAS 指向的索引款目「{STAR_ALIAS[r["see"]]}」不存在')
        elif r['star'] == '1' and name_key(r['see']) not in idx_names:
            errs.append(f'對照表 {r["seq"]}「{r["entry"]}」標＊而索引無「{r["see"]}」')
    for r in idx:
        nums = [int(x) for x in r['letters'].split(',') if x]
        if not nums:
            errs.append(f'索引 {r["seq"]}「{r["entry"]}」無函號')
        if any(not (1 <= n <= 1286) for n in nums):
            errs.append(f'索引 {r["seq"]}「{r["entry"]}」函號越界 {nums}')
        if nums != sorted(nums):
            errs.append(f'索引 {r["seq"]}「{r["entry"]}」函號未遞增 {nums}')
    if quiet:
        return errs
    for e in errs[:40]:
        print('✗', e)
    if errs:
        print(f'build-fu-yizha-backmatter --check：{len(errs)} 項錯')
        sys.exit(1)
    print(f'build-fu-yizha-backmatter --check：通過（對照表 {len(tab)}、索引 {len(idx)}）')


if __name__ == '__main__':
    if '--check' in sys.argv:
        check()
    elif '--pending' in sys.argv:
        build('pending')
    elif '--crop' in sys.argv:
        build('crop', sys.argv[sys.argv.index('--crop') + 1])
    else:
        build()
