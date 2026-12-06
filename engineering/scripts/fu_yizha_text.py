"""《傅斯年遺札》未校辨讀稿的標點、註號、引號正規化與人名比對。純函式，不讀檔，供
build-fu-yizha-public.py 呼叫，test-fu-yizha-public.py 測。

只處理標點、註號、結構；辨讀錯字不改（那是校訂）。

註號：原書腳註號為上標阿拉伯數字，逐頁自 1 起編（同頁數函共用一組序號）；Vision 把上標讀成
「'」「’」「"」、行末的「「」或數字本身。判準見 find_candidates()。
"""
import re

HAN = '一-鿿㐀-䶿'
CJK_PUNCT = '。，、；：！？」』）〕】'
RE_HAN = re.compile(f'[{HAN}]')
RE_LATIN = re.compile(r'[A-Za-z]')

# 數字之後接這些字者是數量或序號，不是註號
NUM_FOLLOW = set('0123456789.．,，%年月日號号頁页版條条期卷冊册元角分時时點点歲岁人次個个件封張张箱包本部種种項项位名份尺寸里斤兩两倍成')
# 頁眉漏進正文（「•傅斯年遺札•」「•一九四八年．」）
RUNHEAD_IN = re.compile(r'[•·．.\s]*傅斯年遺札[•·．.\s]*|[•·．]\s*[一—－-]九[〇一二三四五六七八九]{2}年\s*[•·．.]\s*')
ATTACH_HEAD = re.compile(r'^附[一二三四五六七八九十]?[（(]?[一二三四五六七八九十\d]{0,2}[）)]?\s*[：:]')
LIST_HEAD = re.compile(r'^\s*(?:[一二三四五六七八九十]{1,3}、|[（(][一二三四五六七八九十]{1,3}[）)])')
INLINE_NOTE = re.compile(r'\[編按(\d+)\]')   # 校訂稿 texts/*.txt 的註號寫法


def is_han(ch):
    return bool(ch) and bool(RE_HAN.match(ch))


def is_cjkish(ch):
    return bool(ch) and (is_han(ch) or ch in CJK_PUNCT or ch in '（「『')


def is_english(text):
    """拉丁字母多於漢字者以英文函處理：中文標點規則一概不套。"""
    return len(RE_LATIN.findall(text)) > 2 * len(RE_HAN.findall(text))


def strip_runhead(line):
    """去掉漏進正文行的頁眉片段；回傳 (新行, 去掉幾處)。"""
    new, n = RUNHEAD_IN.subn('', line)
    return new, n


def find_candidates(line, is_last_on_line=True, lone=()):
    """一行內疑為上標註號的字元。回傳 [(位置, 類別, 數字或 None)]。

    類別：
      sym    「'」「"」：漢字或中文標點旁，原書正文不用半形引號、撇號
      curly  不成對的彎引號（位置由 lone_quotes() 給）：引號成對者留給 convert_quotes()
      lbr    行末的「「」：直排規則開引號不落行末
      star   單一「*」「＊」，漢字旁、不接「號」、不成串
      digit  單一數字，左鄰漢字或中文標點，右鄰不是數量詞或數字
    """
    out = []
    n = len(line)
    for i, ch in enumerate(line):
        L = line[i - 1] if i > 0 else ''
        R = line[i + 1] if i + 1 < n else ''
        if ch in '\'"':
            if is_cjkish(L) or is_cjkish(R):
                out.append((i, 'sym', None))
        elif i in lone:
            out.append((i, 'curly', None))
        elif ch == '「':
            if line[i + 1:].strip() == '' and is_last_on_line:
                out.append((i, 'lbr', None))
        elif ch in '*＊':
            if (L in '*＊' or R in '*＊' or R == '號'):
                continue
            if is_cjkish(L) or is_cjkish(R):
                out.append((i, 'star', None))
        elif ch.isdigit() and '0' <= ch <= '9':
            if L.isdigit() or RE_LATIN.match(L or ' ') or L in '.．-/:：':
                continue
            if R and (R in NUM_FOLLOW or RE_LATIN.match(R) or R.isdigit()):
                continue
            if not (is_han(L) or (L and L in CJK_PUNCT)):
                continue
            out.append((i, 'digit', int(ch)))
    return out


def match_page(cands, ordinals):
    """一頁之內，本函正文的註號候選對本函在該頁的腳註（頁序號 ordinals，依頁內次序）。

    回傳 (配對 {候選序: 頁序號}, 刪除集合 {候選序})。
    1. 數字候選，其值在本頁本函的頁序號中者，配對。
    2. 其餘符號候選（sym、curly、lbr、star）與尚未配到的頁序號數目相等者，依序配對。
    3. 數目不等者不配：sym、curly、lbr 一律刪除（原書正文不出現這些字形），star 與 digit 保留。
    """
    pair, remove = {}, set()
    left = list(ordinals)
    for k, (_, kind, d) in enumerate(cands):
        if kind == 'digit' and d in left:
            pair[k] = d
            left.remove(d)
    syms = [k for k, c in enumerate(cands) if c[1] != 'digit' and k not in pair]
    if syms and len(syms) == len(left):
        for k, o in zip(syms, sorted(left)):
            pair[k] = o
    for k, c in enumerate(cands):
        if k in pair:
            remove.add(k)
        elif c[1] in ('sym', 'curly', 'lbr'):
            remove.add(k)
    return pair, remove


def is_apostrophe(t, i):
    L = t[i - 1] if i > 0 else ''
    R = t[i + 1] if i + 1 < len(t) else ''
    return t[i] in '‘’' and bool(RE_LATIN.match(L or ' ')) and bool(RE_LATIN.match(R or ' '))


def lone_quotes(texts):
    """全函依序配對彎引號（Vision 讀出的「」『』也算開收）；配不上的彎引號多是上標註號，回傳其 (行序, 位置)。
    英文字間的「’」是撇號，不算。"""
    res = set()
    for openers, closers in (('“「', '”」'), ('‘『', '’』')):
        stack = []
        for li, t in enumerate(texts):
            for i, ch in enumerate(t):
                if is_apostrophe(t, i):
                    continue
                if ch in openers:
                    stack.append((li, i, ch))
                elif ch in closers:
                    if stack:
                        stack.pop()
                    elif ch in '”’':
                        res.add((li, i))
        res.update((li, i) for li, i, ch in stack if ch in '“‘')
    return res


DATEISH = re.compile(r'^[\d廿卅一二三四五六七八九十]+[月日、,，]|^(中華民國|民國|\d)')


def clean_dots(line, stats):
    """漢字右鄰的半形「.」：後接拉丁字母者（英文句末）保留；行首「一.」這類序號保留；
    後接空白者去「.」留空白（空抬或署名與日期之間的空）；後接日期者改空白；其餘刪除。"""
    out = []
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        j = i - 1
        while j >= 0 and line[j] in '\'"’”‘“*＊':   # 左鄰若是註號殘形，往前看一字
            j -= 1
        if ch == '.' and j >= 0 and is_han(line[j]):
            R = line[i + 1] if i + 1 < n else ''
            if RE_LATIN.match(R or ' ') or R == '.':
                stats['dot_kept_latin'] += 1
                out.append(ch)
            elif i == 1 and line[0] in '一二三四五六七八九十':
                stats['dot_kept_list'] += 1
                out.append(ch)
            elif R == ' ' or R == '　':
                stats['dot_removed_space'] += 1
            elif DATEISH.match(line[i + 1:]):
                stats['dot_to_space'] += 1
                out.append(' ')
            else:
                stats['dot_removed'] += 1
            i += 1
            continue
        out.append(ch)
        i += 1
    return ''.join(out)


def convert_quotes(paras, stats):
    """彎引號轉直排引號。只轉旁有漢字或中文標點者；英文字間的「’」是撇號，不動。
    依字形轉後，全函「」『』不成對者，把由彎引號轉來的那幾個依「未開則開、已開則收」重派，
    重派後成對才採用。等長替換，不動字元位置。"""
    MAP = {'“': '「', '”': '」', '‘': '『', '’': '』'}
    flat = []   # (段序, 位置)
    texts = [list(t) for t in paras]
    for pi, t in enumerate(texts):
        for i, ch in enumerate(t):
            if ch in MAP:
                L = t[i - 1] if i > 0 else ''
                R = t[i + 1] if i + 1 < len(t) else ''
                if ch in '‘’' and RE_LATIN.match(L or ' ') and RE_LATIN.match(R or ' '):
                    continue
                if is_cjkish(L) or is_cjkish(R) or (not L.strip() and is_cjkish(R)) or (is_cjkish(L) and not R.strip()):
                    t[i] = MAP[ch]
                    flat.append((pi, i))
                    stats['curly_converted'] += 1
                else:
                    stats['curly_kept'] += 1
    for a, z in ('「」', '『』'):
        conv = [(pi, i) for pi, i in flat if texts[pi][i] in (a, z)]
        if not conv or balanced(texts, a, z):
            continue
        depth, trial = 0, {}
        convset = set(conv)
        for pi, t in enumerate(texts):
            for i, ch in enumerate(t):
                if (pi, i) in convset:
                    trial[(pi, i)] = a if depth == 0 else z
                    depth += 1 if depth == 0 else -1
                elif ch == a:
                    depth += 1
                elif ch == z:
                    depth -= 1
        saved = {k: texts[k[0]][k[1]] for k in trial}
        for (pi, i), c in trial.items():
            texts[pi][i] = c
        if balanced(texts, a, z):
            stats['quotes_rebalanced_letters'] += 1
        else:
            for (pi, i), c in saved.items():
                texts[pi][i] = c
    return [''.join(t) for t in texts]


def balanced(texts, a, z):
    """全函 a、z 成對且不先收後開。texts 為段落字串或字元清單。"""
    depth = 0
    for t in texts:
        for ch in t:
            if ch == a:
                depth += 1
            elif ch == z:
                depth -= 1
                if depth < 0:
                    return False
    return depth == 0


def incipit(paras, english=False, limit=40):
    """首段去稱謂（首個冒號前、且冒號前無逗號者）後，取約 limit 字，斷在標點。"""
    text = ''
    for p in paras:
        t = p.strip()
        if t:
            text = t
            break
    if not text:
        return None
    if english:
        m = re.match(r'^(Dear [^,:]{1,40}|Gentlemen|Sirs?)\s*[,:：，]\s*', text)
        if m:
            text = text[m.end():]
        if len(text) <= limit * 2:
            return text
        cut = text[:limit * 2]
        sp = cut.rfind(' ')
        return (cut[:sp] if sp > limit else cut) + '⋯⋯'
    m = re.search('[：:]', text[:40])
    if m and '，' not in text[:m.start()] and m.end() < len(text):
        text = text[m.end():].lstrip()
    text = text.lstrip('（）　 ')
    if len(text) <= limit:
        return text
    best = None
    for mm in re.finditer('[，。；！？、：]', text[:limit + 1]):
        if mm.start() >= 15:
            best = mm.start()
    if best is not None:
        return text[:best] + '⋯⋯'
    return text[:limit] + '⋯⋯'


def find_people(text, names):
    """names：依長度遞減排好的人名清單。最長優先、不重疊的精確字串比對。回傳 [[起, 迄, 名]]。"""
    taken = [False] * len(text)
    hits = []
    for nm in names:
        start = 0
        while True:
            i = text.find(nm, start)
            if i < 0:
                break
            j = i + len(nm)
            if not any(taken[i:j]):
                hits.append([i, j, nm])
                for k in range(i, j):
                    taken[k] = True
            start = i + 1
    hits.sort()
    return hits
