#!/usr/bin/python3
"""人物權威檔：data/materials/register/persons.tsv（一人一列）與 person-names.tsv（一個稱呼一列）。

讀：
  data/materials/fu-sinian-yizha/backmatter-names.tsv   《遺札》書末對照表與索引（第一手）
  data/materials/fu-sinian-yizha/relations.tsv          函目拆出的收發方
  data/materials/register/names.tsv                     言論集索引線人名表（17 人）
  data/materials/register/mhpeople.tsv                  近史所近現代人物資訊整合系統的 peopleId 與異名（fetch-mhpeople.py）
  data/materials/register/wikidata.tsv                  外部識別碼（fetch-wikidata-persons.py；只收經核對者）
  data/materials/register/person-names-manual.tsv       人工：職務稱謂與期間、限定某函的稱呼、類別更正
  data/processed/search-corpus.json                     言論集語料，只用來量二字稱呼與常用詞同形的程度
產：persons.tsv、person-names.tsv（兩檔進版控；id 一經指派不改，見 assign_ids）。

用法：build-persons.py 重建；--check 核欄位、出處、期間格式、names.tsv 的 person_id（接 validate）。
"""
import csv, json, re, sys, collections, os
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
REG = REPO / 'data/materials/register'
FU = REPO / 'data/materials/fu-sinian-yizha'
PERSONS = REG / 'persons.tsv'
PNAMES = REG / 'person-names.tsv'
MANUAL = REG / 'person-names-manual.tsv'
VARIANTS = Path(os.environ.get('HOME', '')) / '.claude/skills/cjk-print-ocr/variants.tsv'

P_FIELDS = ['id', 'name', 'kind', 'mhpeople', 'cbdb', 'wikidata', 'viaf', 'sources', 'status', 'note']
N_FIELDS = ['person_id', 'form', 'type', 'from', 'to', 'scope', 'source', 'ambiguous', 'note']
TYPES = ['本名', '異寫', '稱號', '字', '號', '別名', '筆名', '異名', '簡稱', '敬稱', '譯名', '外文名', '職務稱謂', '親屬稱謂']
AMBIG = ('multi', 'homograph', 'short')
HOMOGRAPH_MIN = 3          # 二字稱呼在言論集語料出現 3 次以上者視為與常用詞同形
CJK = r'一-鿿\U00020000-\U0002ffff'
LAT = re.compile(r'[A-Za-z]')
TITLE = re.compile(r'(總統|院長|部長|校長|所長|委員長|主席|總幹事|祕書長|秘書長|大使|總裁)$')
KIN = re.compile(r'(夫人|太太|女士)$')
COMPOUND_SURNAMES = ('司徒', '歐陽', '端木', '諸葛', '上官', '皇甫', '尉遲', '公孫', '慕容')
NOT_PERSON = {'工程', '辦法', '友人', '廣元', '國史辦法', '旅費標準', '北京大學', '代蔡元培'}
ORG_SUFFIX = re.compile(r'(長|先生|夫婦|同人|同仁|同學|稿|函|單|書|處|會|院|所|局|館|部|社|府|團|報|校|室|界|司|廳|員|會議|批|記者|編輯|公司|銀行|大學|學校|學院|組)$')
ORG_LATIN = re.compile(r'Inc|Ltd|&|Noble|Ecole|École|Society|Soci[eé]t[eé]|University|Museum|Company|Co\.|Sons|Dept|Press|Bank|Association|Academie|Académie|Institut|Library|Foundation|Fund|Federal|Council|Committee', re.I)

SRC_TAB = '《遺札》書末〈書信關係人名稱對照表〉'
SRC_IDX = '《遺札》書末〈收（發）信方及書信編號索引〉'
SRC_REL = '《遺札》目次函題'
SRC_MH = '近史所近現代人物資訊整合系統'
SRC_NAMES = '言論集索引線人名表 names.tsv'
# 函題（目次）寫法與書末索引不同的人名：函目寫法 → 書末索引寫法。依據：書末索引該名之下列有此函號。
REL_ALIAS = {
    '徐金涑': ('徐金湶', '書末索引「徐金湶 122」，PDF 794 頁圖核過；目次 #122 作「徐金涑」'),
    '朱僕': ('朱偰', '書末索引「朱偰 1068」，PDF 790 頁圖核過；目次 #1068 文字層讀作「朱僕」，未核目次頁圖'),
}


def tsv(p):
    if not p.exists():
        return []
    return list(csv.DictReader((l for l in open(p, encoding='utf-8') if not l.startswith('#')),
                               delimiter='\t', quoting=csv.QUOTE_NONE))


def load_variants():
    v = {}
    if VARIANTS.exists():
        for line in VARIANTS.read_text(encoding='utf-8').split('\n'):
            if not line.strip() or line.startswith('#'):
                continue
            canon, *rest = line.split('\t')
            if canon == 'canon' or len(canon) != 1:
                continue
            for f in rest:
                f = f.strip()
                if len(f) == 1:
                    v[f] = canon
    return v


VAR = load_variants()


def fold(s):
    return ''.join(VAR.get(c, c) for c in s)


def latin_key(s):
    """外文名比對鍵：「姓, 名」轉「名 姓」，去空白、句點、變音，轉小寫。"""
    import unicodedata
    m = re.fullmatch(r'([^,，]+?)\s*[,，]\s*([A-Za-z].*)', s)
    if m:
        s = m.group(2) + ' ' + m.group(1)
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'[\s.\'’\-]', '', s).lower()


def latin_variants(name):
    """外文全名的幾種緊湊寫法：全名、名＋姓、名＋縮寫＋姓、姓（函題多寫成 SvenHedin、Willys R. Peck、Karlgren）。"""
    m = re.fullmatch(r'([^,，]+?)\s*[,，]\s*([A-Za-z].*)', name)
    toks = (m.group(2) + ' ' + m.group(1)).split() if m else name.split()
    if not toks:
        return set()
    last, given = toks[-1], toks[:-1]
    out = {latin_key(' '.join(toks)), latin_key(last)}
    if given:
        out.add(latin_key(given[0] + ' ' + last))
        out.add(latin_key(given[0] + ' ' + ' '.join(g[0] for g in given[1:]) + ' ' + last))
    return out


def is_cjk_name(n):
    return bool(re.fullmatch(f'[{CJK}]{{2,5}}', n))


def is_person(n):
    if not n or n in NOT_PERSON or '函' in n or '稿' in n or '《' in n:
        return False
    if re.fullmatch(f'[{CJK}]{{2,4}}', n):
        return not ORG_SUFFIX.search(n)
    if LAT.search(n):
        return not ORG_LATIN.search(n) and not re.search(f'[{CJK}]', n)
    return False


def split_names(s):
    out = []
    for n in re.split(r'[、，,]', re.sub(r'（[^）]*）', '', s or '')):
        n = re.sub(r'等$', '', n.strip())
        if n:
            out.append(n)
    return out


def surname(name):
    for c in COMPOUND_SURNAMES:
        if name.startswith(c):
            return c
    return name[:1]


# ---------- 人 ----------
class Reg:
    def __init__(self):
        self.people = []                # dict(name, kind, keys:set, sources:set, notes:list)
        self.by_key = {}

    def key(self, name):
        return ('L:' + latin_key(name)) if LAT.search(name) and not re.search(f'[{CJK}]', name) else ('Z:' + fold(name))

    def get(self, name):
        return self.by_key.get(self.key(name))

    def add(self, name, source, prefer=False):
        p = self.get(name)
        if not p:
            p = dict(name=name, kind='外文' if self.key(name).startswith('L:') else '中文', sources=set(), notes=[], keys=set())
            self.people.append(p)
            self.link(p, name)
        elif prefer:
            p['name'] = name
        p['sources'].add(source)
        return p

    def link(self, p, name):
        k = self.key(name)
        p['keys'].add(k)
        self.by_key[k] = p


def build_people(bm, rel, names_tsv, mh):
    R = Reg()
    tab = [r for r in bm if r['table'] == '對照表']
    idx = [r for r in bm if r['table'] == '索引']
    star_alias = {}
    spec = __import__('importlib.util').util.spec_from_file_location('bmx', Path(__file__).with_name('build-fu-yizha-backmatter.py'))
    bmx = __import__('importlib.util').util.module_from_spec(spec)
    spec.loader.exec_module(bmx)
    star_alias = bmx.STAR_ALIAS
    # 1 索引：收發信人本名的第一手寫法
    for r in idx:
        if is_person(r['entry']):
            R.add(r['entry'], f'{SRC_IDX}（書頁 {r["book_page"]}）', prefer=True)
    # 2 對照表的參照對象；外文全名與索引「姓, 名」相合者併為一人，名稱取對照表全名
    for r in tab:
        see = r['see']
        p = R.get(see)
        alias = star_alias.get(see)
        if not p and alias:
            p = R.get(alias)
        if p:
            if p['kind'] == '外文' and not re.search(',', see):
                p['name'] = see
            R.link(p, see)
            p['sources'].add(f'{SRC_TAB}（書頁 {r["book_page"]}）')
        else:
            R.add(see, f'{SRC_TAB}（書頁 {r["book_page"]}）')
    # 3 函目收發方；函題寫的是對照表收錄的譯名或稱號（如伯希和、史祿國）且該形式只對一人者，併入其人
    tab_form = collections.defaultdict(set)
    for r in tab:
        for f in r['forms'].split('、'):
            tab_form[f].add(R.key(r['see']))
    for r in rel:
        for f in ('senders', 'recipients'):
            for n in split_names(r[f]):
                if not is_person(n):
                    continue
                p = R.get(n)
                if not p and len(tab_form.get(n, ())) == 1:
                    p = R.by_key.get(next(iter(tab_form[n])))
                if not p and n in REL_ALIAS:
                    p = R.get(REL_ALIAS[n][0])
                    if p:
                        R.link(p, n)
                if not p and LAT.search(n):
                    # 函目拉丁字母人名多無空白（如 Karlgren、Pelliot）：與既有外文人的姓相合且唯一者併入
                    k = latin_key(n)
                    cand = [q for q in R.people if q['kind'] == '外文' and k in latin_variants(q['name'])]
                    if len(cand) == 1:
                        p = cand[0]
                        R.link(p, n)
                if p:
                    p['sources'].add(SRC_REL)
                else:
                    R.add(n, SRC_REL)
    # 4 言論集索引線
    for r in names_tsv:
        p = R.get(r['display']) or R.add(r['display'], SRC_NAMES)
        p['sources'].add(SRC_NAMES)
    return R


def assign_ids(R):
    old = {r['name']: r for r in tsv(PERSONS)}
    old_keys = {}
    for r in old.values():
        old_keys[R.key(r['name'])] = r['id']
    used = {r['id'] for r in old.values()}
    nxt = max((int(i[1:]) for i in used), default=0) + 1
    for p in R.people:
        pid = next((old_keys[k] for k in p['keys'] if k in old_keys), None)
        if not pid:
            pid = f'P{nxt:04d}'
            nxt += 1
        p['id'] = pid
    return {p['id']: p for p in R.people}


# ---------- 稱呼 ----------
def classify(form, target, same_person_forms):
    tgt_latin = bool(LAT.search(target)) and not re.search(f'[{CJK}]', target)
    form_latin = bool(LAT.search(form)) and not re.search(f'[{CJK}]', form)
    if tgt_latin:
        if form_latin:
            return '簡稱' if latin_key(form) in latin_key(target) else '外文名'
        return '職務稱謂' if TITLE.search(form) else '譯名'
    if form_latin or re.search(r'[A-Za-z]', form):
        return '外文名'
    if TITLE.search(form):
        return '職務稱謂'
    if KIN.search(form):
        return '親屬稱謂'
    if len(form) == 2 and form[1] in '老翁' and any(f != form and f[0] == form[0] for f in same_person_forms):
        return '敬稱'
    return '稱號'


def speech_counts(forms):
    p = REPO / 'data/processed/search-corpus.json'
    txt = '\n'.join(r.get('text', '') for r in json.loads(p.read_text(encoding='utf-8'))['records'])
    return {f: txt.count(f) for f in forms}


def build():
    bm = tsv(FU / 'backmatter-names.tsv')
    rel = tsv(FU / 'relations.tsv')
    names_tsv = tsv(REG / 'names.tsv')
    mh = {r['name']: r for r in tsv(REG / 'mhpeople.tsv')}
    wd = {r['name']: r for r in tsv(REG / 'wikidata.tsv')}
    R = build_people(bm, rel, names_tsv, mh)
    P = assign_ids(R)
    rows = []

    def add(pid, form, typ, source, frm='', to='', scope='', note=''):
        rows.append(dict(person_id=pid, form=form, type=typ, **{'from': frm, 'to': to}, scope=scope, source=source,
                         ambiguous='', note=note))

    # 本名（含外文人在索引裡的「姓, 名」寫法、函目裡的拉丁字母寫法）
    for p in R.people:
        add(p['id'], p['name'], '本名', '；'.join(sorted(p['sources'])))
    # 對照表
    tab = [r for r in bm if r['table'] == '對照表']
    forms_of = collections.defaultdict(set)
    for r in tab:
        p = R.get(r['see'])
        for f in r['forms'].split('、'):
            forms_of[p['id']].add(f)
    for r in tab:
        p = R.get(r['see'])
        for f in r['forms'].split('、'):
            typ = classify(f, p['name'] if p['kind'] == '中文' else r['see'], forms_of[p['id']])
            add(p['id'], f, typ, f'{SRC_TAB}（書頁 {r["book_page"]}）',
                *(('不明', '不明') if typ == '職務稱謂' else ('', '')))
    # 外文人的其他寫法（索引「姓, 名」、函目拉丁字母）作外文名
    seen = {(x['person_id'], x['form']) for x in rows}
    for r in bm:
        if r['table'] == '索引' and is_person(r['entry']) and LAT.search(r['entry']):
            p = R.get(r['entry'])
            if p and (p['id'], r['entry']) not in seen:
                add(p['id'], r['entry'], '外文名', f'{SRC_IDX}（書頁 {r["book_page"]}）')
                seen.add((p['id'], r['entry']))
    for n, (canon, basis) in REL_ALIAS.items():
        p = R.get(canon)
        if p:
            add(p['id'], n, '異寫', SRC_REL, note=basis)
            seen.add((p['id'], n))
    for r in rel:
        for f in ('senders', 'recipients'):
            for n in split_names(r[f]):
                if is_person(n) and LAT.search(n):
                    p = R.get(n)
                    if p and (p['id'], n) not in seen:
                        add(p['id'], n, '外文名', SRC_REL)
                        seen.add((p['id'], n))
    # 近史所異名
    for p in R.people:
        m = mh.get(p['name'])
        if not m or m['status'] != 'ok':
            continue
        p['mhpeople'] = m['people_id']
        if fold(m['name_main']) != fold(p['name']):
            p.setdefault('flags', []).append(f'近史所本名作「{m["name_main"]}」')
        for a in m['aliases'].split('｜'):
            a = a.strip()
            if not a or a == p['name'] or a in ('無資料',):
                continue
            typ = '外文名' if LAT.search(a) else '異名'
            add(p['id'], a, typ, f'{SRC_MH}（peopleId {m["people_id"]}）')
    # 言論集索引線的 patterns_zh
    for r in names_tsv:
        p = R.get(r['display'])
        for f in (r.get('patterns_zh') or '').split(';'):
            f = f.strip()
            if f and f != r['display']:
                add(p['id'], f, '職務稱謂' if TITLE.search(f) else '稱號', SRC_NAMES + f'（{r["source"]}）',
                    frm='不明', to='不明', scope=r['works'])
    # 人工
    for r in tsv(MANUAL):
        p = R.get(r['name'])
        if not p:
            sys.exit(f'person-names-manual.tsv：「{r["name"]}」不在人物表')
        same = [x for x in rows if x['person_id'] == p['id'] and x['form'] == r['form'] and not x['scope'] and not r['scope']]
        if same and r['type']:
            for x in same:     # 類別更正
                x['type'] = r['type']
                x['note'] = (x['note'] + '；' if x['note'] else '') + f'類別依 {r["source"]}'
            continue
        add(p['id'], r['form'], r['type'], r['source'], r['from'], r['to'], r['scope'], r.get('note', ''))
    # 冠姓字號：姓＋二字的字或號（李＋濟之＝李濟之、胡＋適之＝胡適之）。只取兩個漢字、無範圍限制、
    # 本身不以姓起頭的稱號、字、號；同形撞到他人者由下方歧義標記處理（multi:）。
    base = {x['person_id']: x['form'] for x in rows if x['type'] == '本名'}
    have = {(x['person_id'], x['form']) for x in rows}
    derived = []
    for x in rows:
        if x['type'] not in ('稱號', '字', '號', '異名') or x['scope'] or not re.fullmatch(f'[{CJK}]{{2}}', x['form']):
            continue
        name = base.get(x['person_id'], '')
        sn = surname(name) if is_cjk_name(name) else ''
        if not sn or x['form'].startswith(sn) or TITLE.search(x['form']):
            continue
        f = sn + x['form']
        if (x['person_id'], f) not in have:
            have.add((x['person_id'], f))
            derived.append(dict(person_id=x['person_id'], form=f, type='稱號', **{'from': '', 'to': ''}, scope='',
                                source='由姓與字號組合（' + x['form'] + '）', ambiguous='', note='冠姓字號'))
    rows.extend(derived)
    print(f'冠姓字號衍生 {len(derived)} 形')
    # 合併同人同形同範圍者的出處
    merged = collections.OrderedDict()
    for x in rows:
        k = (x['person_id'], x['form'], x['scope'], x['from'], x['to'])
        if k in merged:
            y = merged[k]
            if x['source'] not in y['source']:
                y['source'] += '；' + x['source']
            if TYPES.index(x['type']) < TYPES.index(y['type']) and y['type'] in ('異名', '外文名'):
                y['type'] = x['type']
        else:
            merged[k] = x
    rows = list(merged.values())
    # 歧義：同形多人、單字、與常用詞同形
    by_form = collections.defaultdict(set)
    for x in rows:
        if not x['scope']:
            by_form[x['form']].add(x['person_id'])
    two = sorted({x['form'] for x in rows if re.fullmatch(f'[{CJK}]{{2}}', x['form'])})
    cnt = speech_counts(two)
    review = {r['form']: r for r in tsv(REG / 'homograph-review.tsv')}
    unreviewed = sorted({f for f, c in cnt.items() if c >= HOMOGRAPH_MIN and f not in review})
    if unreviewed:
        print(f'homograph-review.tsv 未審 {len(unreviewed)} 形（暫作 homograph）：' + '、'.join(unreviewed))
    for x in rows:
        tags = []
        others = sorted(by_form[x['form']] - {x['person_id']}) if not x['scope'] else []
        if others:
            tags.append('multi:' + ','.join(others))
        if re.fullmatch(f'[{CJK}]', x['form']):
            tags.append('short')
        verdict = review.get(x['form'], {}).get('verdict')
        if verdict == 'homograph' or (cnt.get(x['form'], 0) >= HOMOGRAPH_MIN and verdict != 'name'):
            tags.append(f'homograph:{cnt.get(x["form"], 0)}')
        x['ambiguous'] = ';'.join(tags)
    rows.sort(key=lambda x: (x['person_id'], TYPES.index(x['type']), x['form'], x['scope']))
    # 外部識別碼與狀態
    for p in R.people:
        w = wd.get(p['name'], {})
        p['wikidata'] = w.get('wikidata', '') if w.get('status') == 'ok' else ''
        p['viaf'] = w.get('viaf', '') if w.get('status') == 'ok' else ''
        p['cbdb'] = w.get('cbdb', '') if w.get('status') == 'ok' else ''
        srcs = p['sources']
        first = any(s.startswith(SRC_TAB) or s.startswith(SRC_IDX) for s in srcs)
        p['status'] = 'ok' if first or p.get('mhpeople') or SRC_NAMES in srcs else '待核'
        notes = list(p.get('flags', []))
        if not first and SRC_REL in srcs:
            notes.append('只見於函題，書末兩表未收')
        p['note'] = '；'.join(notes)
    with open(PERSONS, 'w', encoding='utf-8', newline='') as f:
        f.write('# 人物權威檔，一人一列。engineering/scripts/build-persons.py 產生；id 一經指派不改（重建時依本名比對沿用舊 id，新人接續編號）。'
                '稱呼形式在 person-names.tsv。欄位說明見 data/materials/fu-sinian-yizha/README.md「人物權威檔」節。\n')
        w = csv.DictWriter(f, P_FIELDS, delimiter='\t', quoting=csv.QUOTE_NONE, lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        for p in sorted(R.people, key=lambda p: p['id']):
            w.writerow(dict(p, sources='；'.join(sorted(p['sources']))))
    with open(PNAMES, 'w', encoding='utf-8', newline='') as f:
        f.write('# 稱呼形式，一形一人一列。engineering/scripts/build-persons.py 產生，不手改；人工增補與更正寫 person-names-manual.tsv。\n')
        w = csv.DictWriter(f, N_FIELDS, delimiter='\t', quoting=csv.QUOTE_NONE, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    sync_names_tsv(R)
    tc = collections.Counter(x['type'] for x in rows)
    print(f'人物 {len(R.people)}；稱呼 {len(rows)}：' + '，'.join(f'{t} {tc[t]}' for t in TYPES if tc[t]))
    ac = collections.Counter(t.split(':')[0] for x in rows for t in x['ambiguous'].split(';') if t)
    print('歧義：' + '，'.join(f'{k} {v}' for k, v in sorted(ac.items())))
    check()


def sync_names_tsv(R):
    """names.tsv（言論集索引線）末欄 person_id 指向本檔；只改這一欄，其餘照舊。"""
    p = REG / 'names.tsv'
    lines = p.read_text(encoding='utf-8').split('\n')
    out = []
    header = None
    for l in lines:
        if l.startswith('#') or not l:
            out.append(l)
            continue
        cols = l.split('\t')
        if header is None:
            header = cols
            if header[-1] != 'person_id':
                header = header + ['person_id']
            out.append('\t'.join(header))
            continue
        n = len(header)
        cols = (cols + [''] * n)[:n]
        cols[-1] = R.get(cols[header.index('display')])['id']
        out.append('\t'.join(cols))
    p.write_text('\n'.join(out), encoding='utf-8')


DATE = re.compile(r'^(\d{4}(-\d{2}(-\d{2})?)?|不明)$')


def check(quiet=False):
    errs = []
    P = tsv(PERSONS)
    N = tsv(PNAMES)
    if not P or list(P[0]) != P_FIELDS:
        errs.append('persons.tsv 欄位不符')
    if not N or list(N[0]) != N_FIELDS:
        errs.append('person-names.tsv 欄位不符')
    ids = [p['id'] for p in P]
    if len(set(ids)) != len(ids):
        errs.append('persons.tsv id 重複')
    idset = set(ids)
    for p in P:
        if not re.fullmatch(r'P\d{4}', p['id']) or not p['name']:
            errs.append(f'persons {p["id"]} id 或 name 不合')
        if not p['sources']:
            errs.append(f'persons {p["id"]} {p["name"]} 無出處')
        if p['status'] not in ('ok', '待核'):
            errs.append(f'persons {p["id"]} status {p["status"]}')
        if p['wikidata'] and not re.fullmatch(r'Q\d+', p['wikidata']):
            errs.append(f'persons {p["id"]} wikidata 格式')
    has_name = collections.Counter()
    for x in N:
        k = f'{x["person_id"]}「{x["form"]}」'
        if x['person_id'] not in idset:
            errs.append(f'person-names {k} person_id 不存在')
        if x['type'] not in TYPES:
            errs.append(f'person-names {k} 類別 {x["type"]} 不在封閉集合')
        if not x['source'].strip():
            errs.append(f'person-names {k} 無出處')
        if x['type'] == '職務稱謂':
            if not (DATE.match(x['from']) and DATE.match(x['to'])):
                errs.append(f'person-names {k} 職務稱謂期間須填起迄（YYYY、YYYY-MM、YYYY-MM-DD）或「不明」：{x["from"]}–{x["to"]}')
            elif x['from'] != '不明' and x['to'] != '不明' and x['from'] > x['to']:
                errs.append(f'person-names {k} 期間起大於迄')
        elif x['from'] or x['to']:
            errs.append(f'person-names {k} 非職務稱謂不填期間')
        for t in filter(None, x['ambiguous'].split(';')):
            if t.split(':')[0] not in AMBIG:
                errs.append(f'person-names {k} ambiguous 標記 {t} 不在封閉集合')
            if t.startswith('multi:') and any(o not in idset for o in t[6:].split(',')):
                errs.append(f'person-names {k} multi 指向不存在的人')
        if x['type'] == '本名':
            has_name[x['person_id']] += 1
    for p in P:
        if not has_name[p['id']]:
            errs.append(f'persons {p["id"]} 無本名列')
    for r in tsv(REG / 'names.tsv'):
        if r.get('person_id') not in idset:
            errs.append(f'names.tsv「{r["display"]}」person_id {r.get("person_id")} 不在 persons.tsv')
    if quiet:
        return errs
    for e in errs[:40]:
        print('✗', e)
    if errs:
        print(f'build-persons --check：{len(errs)} 項錯')
        sys.exit(1)
    print(f'build-persons --check：通過（人物 {len(P)}、稱呼 {len(N)}）')
    return errs


if __name__ == '__main__':
    if '--check' in sys.argv:
        check()
    else:
        build()
