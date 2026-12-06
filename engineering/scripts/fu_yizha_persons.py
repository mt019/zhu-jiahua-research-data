"""《遺札》正文人物比對：讀人物權威檔（data/materials/register/persons.tsv、person-names.tsv），
對一段文字找出全部稱呼形式，再依函的收發人、日期與上下文判定所指何人。純函式，供 build-fu-yizha-public.py 與測試共用。

規則（README「人物比對」節同步）：
  - 精確字串比對；中文形式最長優先、不重疊；拉丁字母形式須前後不接字母。
  - 字號類（稱號、字、號、異名、敬稱）另生冠姓形（騮先 → 朱騮先），與原形同指。
  - 只限某函的稱呼（scope 有值）只在該函比對。
  - 職務稱謂依函的日期與該稱謂的適用期間判定：函的日期落在期間內才算；期間不明或函的日期只到年而跨期間端點者，標 ambiguous。
  - 同一形式對多人：收發人之一者勝；否則本函正文另見其本名者勝；仍不止一人者標 ambiguous，不給 id，只列 candidates。
  - 與常用詞同形者（person-names.tsv 的 ambiguous 欄 homograph）：後接敬稱（先生、兄、公、君、老、師等），或前一字不是漢字
    （段首、標點、空白之後）才連結，否則標 ambiguous（「救濟之」的濟之不連結，「。濟之來信」連結）。
  - 只出自近史所異名的二字形式（書末對照表未收）比照與常用詞同形者處理。
  - 不比對：單字形式（short）、不足三個字母的拉丁字母形式、只出自近史所異名而與常用詞同形者、只出自近史所的單詞拉丁字母異名；這些形式仍在權威檔，只是不進正文比對。
"""
import csv, re, collections
from pathlib import Path

REG = Path(__file__).resolve().parents[2] / 'data/materials/register'
CJK = '一-鿿\U00020000-\U0002ffff'
LAT = re.compile(r'[A-Za-z]')
STYLE_TYPES = {'稱號', '字', '號', '異名', '敬稱'}
HONORIFIC = re.compile(r'^(先生|兄|吾兄|仁兄|學長|公|君|老|師|夫子|丈|翁|夫人)')
COMPOUND_SURNAMES = ('司徒', '歐陽', '端木', '諸葛', '上官', '皇甫', '尉遲', '公孫', '慕容')


def tsv(p):
    return list(csv.DictReader((l for l in open(p, encoding='utf-8') if not l.startswith('#')),
                               delimiter='\t', quoting=csv.QUOTE_NONE))


def surname(name):
    for c in COMPOUND_SURNAMES:
        if name.startswith(c):
            return c
    return name[:1]


def matchable(form, tags, mh_only):
    if 'short' in tags or re.fullmatch(f'[{CJK}]', form):
        return False
    if LAT.search(form) and len(re.findall(r'[A-Za-z]', form)) < 3:
        return False
    if mh_only and 'homograph' in tags:
        return False
    if mh_only and LAT.search(form) and not re.search(r'[\s,]', form.strip()):
        return False     # 近史所的拉丁字母異名只有一個詞者（George、Kung-chao）多為名而非全名，不比對
    return True


class Registry:
    def __init__(self, persons=None, names=None):
        persons = persons if persons is not None else tsv(REG / 'persons.tsv')
        names = names if names is not None else tsv(REG / 'person-names.tsv')
        self.name = {p['id']: p['name'] for p in persons}
        self.kind = {p['id']: p['kind'] for p in persons}
        self.forms_of = collections.defaultdict(list)     # pid → [form]（含本名，供檢索層）
        self.entries = collections.defaultdict(list)      # form → [entry]
        self.scoped = collections.defaultdict(list)       # 函號 → [(form, entry)]
        self.by_name = {}                                 # 本名／異寫／外文名（函目、索引寫法）→ pid，收發方對人用
        for x in names:
            pid = x['person_id']
            tags = set(t.split(':')[0] for t in x['ambiguous'].split(';') if t)
            e = dict(pid=pid, type=x['type'], frm=x['from'], to=x['to'], tags=tags, form=x['form'])
            mh_only = all(s.strip().startswith('近史所') for s in x['source'].split('；'))
            if x['form'] not in self.forms_of[pid]:
                self.forms_of[pid].append(x['form'])
            if x['type'] in ('本名', '異寫') or (x['type'] == '外文名' and '函題' in x['source'] + x['note']) \
                    or (x['type'] == '外文名' and '索引' in x['source']):
                self.by_name.setdefault(x['form'], pid)
            if not matchable(x['form'], tags, mh_only):
                continue
            if mh_only and re.fullmatch(f'[{CJK}]{{2}}', x['form']):
                e['tags'] = tags | {'weak'}   # 只出自近史所的二字異名，書末對照表未收：與常用詞同形者照辦（兄其勉之）
            if x['scope']:
                for s in re.split(r'[,，、;\s]+', x['scope']):
                    if s:
                        self.scoped[s].append((x['form'], e))
                continue
            self.entries[x['form']].append(e)
            # 冠姓形
            if x['type'] in STYLE_TYPES and self.kind.get(pid) == '中文' and re.fullmatch(f'[{CJK}]{{1,3}}', x['form']):
                sn = surname(self.name[pid])
                if not x['form'].startswith(sn):
                    d = dict(e, form=sn + x['form'], derived=True, tags=e['tags'] - {'short', 'homograph', 'weak'})
                    self.entries[sn + x['form']].append(d)
        zh = sorted((f for f in self.entries if not LAT.search(f)), key=lambda f: (-len(f), f))
        la = sorted((f for f in self.entries if LAT.search(f)), key=lambda f: (-len(f), f))
        self.re_zh = re.compile('|'.join(map(re.escape, zh))) if zh else None
        self.re_la = re.compile(r'(?<![A-Za-z])(?:' + '|'.join(map(re.escape, la)) + r')(?![A-Za-z])') if la else None

    def person_of(self, name):
        return self.by_name.get(name)

    # ---------- 比對 ----------
    def spans(self, text, letter_id=None):
        """回傳 [(起, 迄, form, [entry])]，最長優先、不重疊。"""
        cand = []
        for rx in (self.re_zh, self.re_la):
            if rx:
                for m in rx.finditer(text):
                    cand.append((m.start(), m.end(), m.group(0), self.entries[m.group(0)]))
        if letter_id:
            for form, e in self.scoped.get(str(letter_id), []) + self.scoped.get(str(letter_id).split('-')[0], []):
                i = text.find(form)
                while i >= 0:
                    cand.append((i, i + len(form), form, [e]))
                    i = text.find(form, i + 1)
        cand.sort(key=lambda c: (-(c[1] - c[0]), c[0]))
        taken = [False] * len(text)
        out = []
        for a, b, f, es in cand:
            if any(taken[a:b]):
                continue
            for k in range(a, b):
                taken[k] = True
            out.append((a, b, f, es))
        out.sort()
        return out


def date_range(iso):
    """函的日期（YYYY、YYYY-MM、YYYY-MM-DD 或 None）→ (起, 迄) 字串，可與 YYYY-MM-DD 比大小。"""
    if not iso:
        return None
    p = iso.split('-')
    if len(p) == 3:
        return iso, iso
    if len(p) == 2:
        return iso + '-01', iso + '-31'
    return iso + '-01-01', iso + '-12-31'


def norm_bound(s, end=False):
    if not s or s == '不明':
        return None
    p = s.split('-')
    if len(p) == 1:
        return s + ('-12-31' if end else '-01-01')
    if len(p) == 2:
        return s + ('-31' if end else '-01')
    return s


def title_fit(e, letter_dates):
    """職務稱謂：'yes'、'no'、'unknown'。"""
    a, b = norm_bound(e['frm']), norm_bound(e['to'], end=True)
    if a is None or b is None or not letter_dates:
        return 'unknown'
    s, t = letter_dates
    if s >= a and t <= b:
        return 'yes'
    if t < a or s > b:
        return 'no'
    return 'unknown'


def resolve(text, a, b, form, entries, parties, letter_dates, names_in_letter):
    """一處命中 → dict(id?, candidates?, ambiguous?)；回傳 None 表示不標（職務稱謂不在任期）。"""
    es = []
    fits = collections.defaultdict(set)
    for e in entries:
        if e['type'] == '職務稱謂':
            fit = title_fit(e, letter_dates)
            if fit == 'no':
                continue
            fits[e['pid']].add(fit)
        es.append(e)
    pids = sorted({e['pid'] for e in es})
    if not pids:
        return None
    if len(pids) > 1:
        p1 = [p for p in pids if p in parties]
        if len(p1) == 1:
            pids = p1
        else:
            p2 = [p for p in pids if p in names_in_letter]
            if len(p2) == 1:
                pids = p2
    if len(pids) > 1:
        return dict(candidates=pids, ambiguous=True)
    pid = pids[0]
    mine = [e for e in es if e['pid'] == pid]
    out = dict(id=pid)
    weak = all(e['tags'] & {'short', 'homograph', 'weak'} for e in mine)
    left_free = a == 0 or not re.match(f'[{CJK}]', text[a - 1])
    if weak and not HONORIFIC.match(text[b:b + 3]) and not left_free:
        out['ambiguous'] = True
    if all(e['type'] == '職務稱謂' for e in mine) and 'yes' not in fits[pid]:
        out['ambiguous'] = True
    return out
