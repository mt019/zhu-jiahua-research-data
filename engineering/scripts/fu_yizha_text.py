"""《傅斯年遺札》未校辨讀稿的標點、註號、引號正規化與人名比對。純函式，不讀檔，供
build-fu-yizha-public.py 呼叫，test-fu-yizha-public.py 測。

只處理標點、註號、結構；辨讀錯字不改（那是校訂）。

註號：原書腳註號為上標阿拉伯數字，逐頁自 1 起編（同頁數函共用一組序號）；Vision 把上標讀成
「'」「’」「"」、行末的「「」或數字本身。判準見 find_candidates()。
"""
import collections, re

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


def find_en_candidates(line):
    """英文行的上標註號殘形：拉丁字母、數字、句點、右括號後緊接「'」「’」「"」，其後不是字母（「Pettiot',」）。類別 esym：
    配不上時照留（英文撇號、引號），只有本頁未配腳註數目相等時才依序配。字尾為 s 者（複數所有格）不算。"""
    out = []
    for i, ch in enumerate(line):
        if ch in '\'’"' and i > 0 and (RE_LATIN.match(line[i - 1]) or line[i - 1] in '0123456789.)：:') and line[i - 1] not in 'sS':   # 數字、句點、右括號後的撇號也是註號殘形（#1219「September 22, 1923'」，2026-12-08）
            R = line[i + 1] if i + 1 < len(line) else ''
            if not RE_LATIN.match(R or ' ') and line[:i].count('"') % 2 == 0 and line.count(ch) == 1:
                out.append((i, 'esym', None))
    return out


def find_candidates(line, is_last_on_line=True, lone=()):
    """一行內疑為上標註號的字元。回傳 [(位置, 類別, 數字或 None)]。

    類別：
      sym    「'」「"」：漢字或中文標點旁，原書正文不用半形引號、撇號
      curly  不成對的彎引號（位置由 lone_quotes() 給）：引號成對者留給 convert_quotes()
      lbr    行末的「「」：直排規則開引號不落行末
      star   單一「*」「＊」，漢字旁、不接「號」、不成串
      digit  單一數字，左鄰漢字或中文標點，右鄰不是數量詞或數字
      gap    敬空處多讀出的「，」「、」「。」（「，，」「，、」「，。」）；一律刪去
      pm     標點之後多出的「！？；、，：」（「年。！」「大鑒：？」）；配不上者刪去
      qm     漢字後接「，」「：」的「？」（「一事？，」）；配不上者照留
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
        elif L and ((L in '，、' and ch in '，、。') or (L == '：' and ch == '：')):
            out.append((i, 'gap', None))   # 敬空處（頁圖為一段空白）多讀出的標點：一律刪去（#325「，，」、#748「，。」、#983「，、」）
        elif ch in '！？；、，：。' and L and L in '。：？' and not (ch in '！？' and L == '！') and not (ch == '。' and L in '：？'):
            out.append((i, 'pm', None))   # 句末、冒號之後多出的標點：上標註號讀成標點（「年。！」「大鑒：？」「何如？！」「定明。。」），配不上者刪去（2026-12-08）
        elif ch == '？' and R in '，：。' and is_han(L):
            out.append((i, 'qm', None))   # 「事？，弟意」：上標註號讀成「？」（#186、#245）；配不上照留
        elif ch in '*＊':
            if (L in '*＊' or R in '*＊' or R == '號'):
                continue
            if is_cjkish(L) or is_cjkish(R):
                out.append((i, 'star', None))
        elif ch.isdigit() and '0' <= ch <= '9':
            if L.isdigit() or RE_LATIN.match(L or ' ') or L in '.．-/:':
                continue
            if L == '：' and not is_han(R) and R != '':   # 「彥堂我兄：²連接」之註號接漢字；「：3，」「：10」不算；稱謂行末「兄：²」（R 為空）算（2026-12-08，電報稿稱謂行）
                continue
            # 「骨場（？）³，」：右括號、右引號後的數字接逗號句號者也是註號（2026-12-07 補）
            after_close = L in '）」』' and R in '，。；、'
            if R and not after_close and (R in NUM_FOLLOW or RE_LATIN.match(R) or R.isdigit()):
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
    3. 數目不等者不配：sym、curly、lbr、pm 一律刪除（原書正文不出現這些字形），star 與 digit 保留。
    """
    pair, remove = {}, set()
    left = list(ordinals)
    for k, (_, kind, d) in enumerate(cands):
        if kind == 'digit' and d in left:
            pair[k] = d
            left.remove(d)
    syms = [k for k, c in enumerate(cands) if c[1] not in ('digit', 'gap') and k not in pair]
    if syms and len(syms) == len(left):
        for k, o in zip(syms, sorted(left)):
            pair[k] = o
    for k, c in enumerate(cands):
        if k in pair:
            remove.add(k)
        elif c[1] in ('sym', 'curly', 'lbr', 'pm', 'gap'):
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


# ---------- 英文段（lang: 'en'）的標點與空白 ----------
# 英文段＝拉丁字母多於漢字兩倍的段（is_english）。只處理英文片段內的標點：全形標點右鄰（略過空白）為漢字者、
# 括號內或左鄰有漢字者，視為中文片段，照留。2026-12-07 站主逐段點名後補。
FW2ASCII = {'（': '(', '）': ')', '，': ',', '。': '.', '：': ':', '；': ';', '！': '!', '？': '?', '、': ',',
            '「': '"', '」': '"', '『': "'", '』': "'"}
I_GLUED = re.compile(r'(?<![A-Za-z])I(?=(?:am|had|have|was|shall|will|hope|think|know)(?![A-Za-z]))')
ORD_QUOTE = re.compile(r'\b(\d{1,2})\s?["”“\'’](?=\s*(?:century|centuries)\b)')


def ordinal(n):
    n = int(n)
    return f'{n}th' if 10 <= n % 100 <= 20 else f'{n}' + {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')


def _nb(tok, i, step):
    """tok 中自 i 起往 step 方向第一個非空白字元。"""
    j = i + step
    while 0 <= j < len(tok) and tok[j][1] in ' 　':
        j += step
    return tok[j][1] if 0 <= j < len(tok) else ''


def normalize_en(t, stats=None):
    """英文段的全形標點改半形、補空白、序數上標誤讀。回傳 (新字串, 位置對照 list：舊位置 → 新位置，長度 len(t)+1)。
    不改字母（辨讀錯字另以 glyph-fixes.tsv 依頁圖逐條改）。"""
    stats = stats if stats is not None else collections.Counter()
    tok = [(i, ch) for i, ch in enumerate(t)]
    # 1. 序數：「16" century」→「16th century」（數字後緊接引號、下一詞為 century 才改）
    s = ''.join(c for _, c in tok)
    for m in reversed(list(ORD_QUOTE.finditer(s))):
        q = m.end() - 1
        suf = ordinal(m.group(1))[len(m.group(1)):]
        a = m.start(1) + len(m.group(1))
        tok[a:q + 1] = [(None, c) for c in suf]
        stats['en_ordinal'] += 1
    # 1b. 「Iam」「Ihad」：Vision 吃掉 I 後的空格（第 1 卷 PDF 237 頁圖作「I am,」）
    s = ''.join(c for _, c in tok)
    for m in reversed(list(I_GLUED.finditer(s))):
        tok.insert(m.start() + 1, (None, ' '))
        stats['en_i_space'] += 1
    # 2. 全形標點：英文片段內者改半形
    pair = {}
    stack = []
    for k, (_, ch) in enumerate(tok):
        if ch == '（':
            stack.append(k)
        elif ch == '）' and stack:
            pair[stack.pop()] = k
    keep, conv = set(), set()
    has_han = bool(RE_HAN.search(t))
    for a, z in pair.items():
        inner = ''.join(c for _, c in tok[a + 1:z])
        if len(RE_HAN.findall(inner)) > len(re.findall(r'[A-Za-z0-9]', inner)):   # 括號內以漢字為主
            keep.update((a, z))
        elif is_han(_nb(tok, a, -1)):   # 左鄰漢字：夾在英文句中的漢字詞（「Koxinga 國姓爺（his name…）」）才改
            j = a - 1
            while j >= 0 and (is_han(tok[j][1]) or tok[j][1] in ' \u3000'):
                j -= 1
            if j < 0 or not RE_LATIN.match(tok[j][1]):
                keep.update((a, z))
    paired = set(pair) | set(pair.values())
    for k, (o, ch) in enumerate(tok):
        if ch not in FW2ASCII or k in keep:
            continue
        if ch in '（）':
            if k not in paired and (is_han(_nb(tok, k, -1)) or is_han(_nb(tok, k, 1))):
                continue
        elif ch in '「」『』':
            # 段內有漢字者，引號照留（中文句裡的英文引文用「」是中文體例）；無漢字的段才改
            if has_han:
                continue
        else:
            L = _nb(tok, k, -1)
            if is_han(_nb(tok, k, 1)) or L in FW2ASCII:
                continue
            if is_han(L):   # 左鄰漢字：只有夾在英文句中的漢字詞（「Hainan 海南島，already」）才算英文片段
                j = k - 1
                while j >= 0 and (is_han(tok[j][1]) or tok[j][1] in ' \u3000'):
                    j -= 1
                if j < 0 or not RE_LATIN.match(tok[j][1]):
                    continue
            # 左側子句（至上一個句末標點或開括號、開引號）漢字多於拉丁字母之半者是中文句，照留
            j = k - 1
            while j >= 0 and tok[j][1] not in '。！？；.!?;（「(':
                j -= 1
            span = ''.join(c for _, c in tok[j + 1:k])
            if 2 * len(RE_HAN.findall(span)) > len(RE_LATIN.findall(span)):
                continue
        tok[k] = (o, FW2ASCII[ch])
        conv.add(o)
        stats['en_fw_converted'] += 1
    # 3. 空白：標點前不留空、後留一空；括號內側不留空（空括號「( )」留一空表原稿空格）；數字間的 , . : 不加空
    out = []
    n = len(tok)
    dq = [k for k, (_, c) in enumerate(tok) if c == '"']
    dq_open, dq_close = (set(dq[0::2]), set(dq[1::2])) if len(dq) % 2 == 0 else (set(), set())
    for k, (o, ch) in enumerate(tok):
        prev = out[-1][1] if out else ''
        nxt = tok[k + 1][1] if k + 1 < n else ''
        if ch == ' ' and (nxt in ',.;:!?)' and not (prev == '(' and nxt == ')')):
            stats['en_space_removed'] += 1
            continue
        if ch == ' ' and prev == '(' and nxt != ')':
            stats['en_space_removed'] += 1
            continue
        if ch == ' ' and prev == ' ':
            stats['en_space_removed'] += 1
            continue
        if ch == '(' and prev and (prev.isalnum() or prev in ',.;:') and not is_han(prev):
            out.append((None, ' '))
            stats['en_space_added'] += 1
        if ch == '“' and prev and RE_LATIN.match(prev):
            out.append((None, ' '))
            stats['en_space_added'] += 1
        out.append((o, ch))
        if ch == '(' and nxt == ')':
            out.append((None, ' '))
            stats['en_space_added'] += 1
            continue
        after = nxt and (RE_LATIN.match(nxt) or nxt in '(“') or (nxt.isdigit() and (ch not in ',.:' or not prev.isdigit()))
        if ch in ',;:!?)”' and after and not (ch in ',.:' and prev.isdigit() and nxt.isdigit()):
            out.append((None, ' '))
            stats['en_space_added'] += 1
        elif (ch == '.' and k + 2 < n and nxt.isupper() and tok[k + 2][1].islower() and prev.islower()
              and len(re.search(r'[A-Za-z]*$', ''.join(c for _, c in out[:-1]) + prev).group(0)) >= 3):
            out.append((None, ' '))   # 「Prof.Pioro」「Chams.Frcs.」：小寫詞後的句點緊接大寫起首的詞，補空
            stats['en_space_added'] += 1
        elif ch == '.' and is_han(prev) and nxt.isupper():
            out.append((None, ' '))   # 「閩南話.The」
            stats['en_space_added'] += 1
        elif ch == '"' and k in dq_open and prev and RE_LATIN.match(prev) and len(out) >= 2:
            out.insert(len(out) - 1, (None, ' '))   # 開引號前補空
            stats['en_space_added'] += 1
        elif ch == '"' and k in dq_close and nxt and RE_LATIN.match(nxt):
            out.append((None, ' '))
            stats['en_space_added'] += 1
        elif ch == '.' and o in conv and nxt and RE_LATIN.match(nxt):
            out.append((None, ' '))   # 由「。」轉來的句點，後接字母者補空
            stats['en_space_added'] += 1
    new = ''.join(c for _, c in out)
    pos = [0] * (len(t) + 1)
    j = 0
    seen = {o: idx for idx, (o, _) in enumerate(out) if o is not None}
    nxt_new = len(out)
    for i in range(len(t), -1, -1):
        if i in seen:
            nxt_new = seen[i]
        pos[i] = nxt_new
    return new, pos


def join_space(prev, t):
    """併段時兩行之間補不補半形空格：兩側都不是漢字或中文標點者補（英文跨行），行尾為字母後的連字號者不補（斷詞）。"""
    if not prev or not t:
        return False
    a, b = prev[-1], t[0]
    if a in ' 　' or b in ' 　':
        return False
    if len(prev) <= 20 and re.match(DATE_START, t) and (re.search(SIG_END + '$', prev) and re.search(r'斯年|學生|弟|[\u4e00-\u9fff]{2}' + SIG_END + '$', prev) or re.search(r'傅斯年$', prev)):   # 署名行與日期行併段（2026-12-08；署名無敬辭而以「傅斯年」結尾者 #62，12-09 補）
        return True
    if is_cjkish(a) or is_cjkish(b) or b in '」』）' or a in '「『（':
        return False
    if a == '-' and len(prev) > 1 and RE_LATIN.match(prev[-2]):
        return False
    if a in '“‘(/' or b in '”’),.;:!?/':
        return False
    return True


def is_page_number(line, book_page):
    """整行是本頁頁碼（容許兩側雜訊與截掉末位：「-1868-」「- 186.」）。"""
    if not book_page:
        return False
    m = re.fullmatch(r'[\s\-—–=~•.·_]*(\d{2,4})[\s\-—–=~•.·_]*', line)
    return bool(m) and str(book_page).startswith(m.group(1)) and len(m.group(1)) >= len(str(book_page)) - 1


# ---------- --check 用的判準（與 normalize_en 分開寫，免得檢查與修正共用同一個函式而必然通過） ----------
FW_PUNCT = '（），。：；「」『』！？、'
RE_EN_FW_BETWEEN = re.compile(r'(?<=[A-Za-z])\s*[（），。：；「」『』！？、]\s*(?=[A-Za-z])')   # 兩側都是拉丁字母的全形標點
RE_EN_QUOTE_GLUED = re.compile(r'[A-Za-z][“「]|[”」][A-Za-z]')
RE_ORD_RESIDUE = re.compile(r'\b\d{1,2}["”“\'’]\s*centur')
RE_PAGENO_PARA = re.compile(r'[\s•.·_]*[\-—–=~][\s\-—–=~•.·_]*\d{2,4}[\s\-—–=~•.·_]*|[\s•.·_]*\d{2,4}[\s•.·_]*[\-—–=~][\s\-—–=~•.·_]*')   # 須帶頁碼兩側的橫線


def note_start_re(terms):
    """正文段不得以「註號＋編者用語」開段（「3 原稿此處空四格。」「5行首自註」），也不得以無號的「原稿此處」「抄者註」開段。
    terms 取 build-fu-yizha-holdings.py 的 NOTE_TERMS（一處定義）。"""
    return re.compile(rf'^\s*(?:[*＊•·\'‘’"“”「]*\s*\d{{1,2}}\s*(?:{terms})|[*＊•·\'‘’"“”「]?\s*(?:原稿此處|原稿如此|抄者註|繕稿者註))')


# ---------- 電報韻目代日、編者補字【】（2026-12-08） ----------
# 韻目代日：前十五日用上平聲，後十五日用上聲、去聲（中華民國交通部《國內電報規則》、《電報新編》；說明見維基百科「代日韻目」）。
# 同一日常有平、上、去聲數字並用，全收；正本是 README「電報日期（韻目代日）」節的表。
_DAY_GROUPS = {
    1: '東董送', 2: '冬腫宋', 3: '江講絳', 4: '支紙寘', 5: '微尾未', 6: '魚語御', 7: '虞麌遇', 8: '齊薺霽',
    9: '佳蟹', 10: '灰賄隊', 11: '真軫震', 12: '文吻問', 13: '元阮願', 14: '寒旱翰', 15: '刪删潸諫',
    16: '先銑霰', 17: '蕭篠嘯', 18: '肴巧效', 19: '豪皓號', 20: '歌哿箇', 21: '麻馬禡', 22: '陽養',
    23: '庚漾梗', 24: '青敬迥', 25: '蒸徑有', 26: '尤宥寢', 27: '侵沁感', 28: '覃勘儉', 29: '鹽豔艷豏', 30: '咸陷卅',
    31: '世引',
}
DAY_CODE = {ch: d for d, chars in _DAY_GROUPS.items() for ch in chars}
DAY_CODE_TAIL = re.compile(r'[。，]\s*(?:代日\s*)?[（(]?([一-鿿])[）)]?(?:（\s*[\d廿卅一二三四五六七八九十]{1,3}\s*日?\s*）)?[。.]?$')


def find_date_codes(text, form_is_telegram):
    """電報段末的單字日期（「斯年。豔。」「斯年。代日（皓）。」）。回傳 [(起, 迄, 字, 日)]。只在函的文件形式含「電」時找。"""
    if not form_is_telegram:
        return []
    m = DAY_CODE_TAIL.search(text)
    if not m or m.group(1) not in DAY_CODE:
        return []
    return [(m.start(1), m.end(1), m.group(1), DAY_CODE[m.group(1)])]


SUPPLIED_RE = re.compile(r'【([^】]{1,12})】')
CABLE_PRE = re.compile(r'(?:\d{3,6}|[〇一二三四五六七八九]{3,6})$')
LABEL_RE = re.compile(r'^(?:表[一二三四五六七八九十]|附圖[一二三四五六七八九十])$')


def find_supplied(text):
    """《遺札》編按凡例十：佚文逕補於正文內，並加【】括符。回傳 [(起, 迄, 內文, 角色)]；起迄含括號。
    角色：cable＝緊接在電報號碼數字（「14496【究】」「二九八〇【歷】」）之後；label＝表圖標籤（【表一】【附圖一】）；其餘 None。"""
    out = []
    for m in SUPPLIED_RE.finditer(text):
        role = 'cable' if CABLE_PRE.search(text[max(0, m.start() - 8):m.start()]) else ('label' if LABEL_RE.match(m.group(1)) else None)
        out.append((m.start(), m.end(), m.group(1), role))
    return out


# ---------- 署名與日期（2026-12-08） ----------
# 排印本署名與日期排在同一行，中間空一段（頁圖：第 1 卷 PDF 264、284、314 等）；Vision 有時吃掉這段空白，
# 有時兩行（署名行、日期行）併段時沒補空白。全書多數寫法為一個半形空格（241 對 91），一律補成一個半形空格。
SIG_END = r'(?:敬上|謹上|謹啟|敬啟|頓首|拜啟|謹呈|敬白|拜上|手啟|再拜|謹白|敬叩|叩上|敬復|敬覆|謹復|[上啟叩白呈])'
DATE_START = r'(?:(?:中華民國|民國)|[廿卅一二三四五六七八九十〇\d]{1,4}年|[一二三四五六七八九十廿卅〇\d]{1,3}月[一二三四五六七八九十廿卅〇\d]|\d{1,2}/\d{1,2}/\d{1,2})'
RE_SIG_DATE = re.compile(rf'^([^。，；：！？「」『』（）]{{1,16}}?{SIG_END})({DATE_START}[^。；：！]*)$')
RE_SIG_END_TAIL = re.compile(rf'[\u4e00-\u9fff{{2}}]{SIG_END}$|{SIG_END}$')
RE_DATE_HEAD = re.compile(rf'^{DATE_START}')


RE_SIG_COLON_DATE = re.compile(rf'^([^。，；：！？「」『』（）]{{1,16}}?(?:{SIG_END}|斯年上?))：((?:{DATE_START}|[二三]十)[^。；：！]*)$')


def space_sig_date(line):
    """單行署名緊接日期（「弟傅斯年敬上四月廿六日」）：補一個半形空格。署名與日期之間的空白被讀成「：」者（「弟斯年：一月卅日」，頁圖為空白）同樣改為空格。"""
    m = RE_SIG_COLON_DATE.match(line) or RE_SIG_DATE.match(line)
    return f'{m.group(1)} {m.group(2)}' if m else line


# ---------- 函題的西文名與中西文間距（2026-12-08） ----------
# 目次抽取把西文名的空白吃掉（ZelligHarris），函題行（正文頁）與 Acrobat 文字層都印作「Zellig Harris」。
# 顯示用的函題、收發信方：先以函題行的寫法還原空白，附件沒有函題行者以大小寫界線補，最後中西文之間補一個半形空格。
RE_CJK_LAT = re.compile(r'([一-鿿])(?=[A-Za-z])|(?<=[A-Za-z])([一-鿿])')   # 只處理拉丁字母；數字與年月日相接（1930年10月）照原樣


def cjk_latin_space(s):
    """中文與拉丁字母之間補一個半形空格（全域中西文間距規則）；全形標點旁不補；數字不處理。"""
    if not s:
        return s
    return RE_CJK_LAT.sub(lambda m: (m.group(1) + ' ') if m.group(1) else (' ' + m.group(2)), s)


def camel_space(s):
    """函題無函題行可對時的後備：小寫接大寫、連續大寫後接名、句點後接字母、&、Ltd.／Co. 之前補空格。"""
    s = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', s)
    s = re.sub(r'(?<=[A-Z]{2})(?=[A-Z][a-z])', ' ', s)
    s = re.sub(r'(?<=[A-Z]\.)(?=[A-Za-z])', ' ', s)
    s = re.sub(r'\s*&\s*', ' & ', s)
    return s


def body_heading_name(head):
    """正文頁函題行（「1219．傅斯年致Zellig Harris（打字件）（9月22日）」）取括號之前、去函號的部分。"""
    h = re.sub(r'^\W{0,3}\s*\d{1,4}\s*[•·．.丶]\s*', '', head or '')
    return re.split(r'[（(]', h)[0].strip()


def respace_name(name, ref):
    """name 去空白後等於 ref 中某一段去空白者，改用 ref 的寫法；找不到回 None。"""
    if not name or not ref:
        return None
    pat = ' ?'.join(re.escape(c) for c in name.replace(' ', ''))
    m = re.search(pat, ref)
    return m.group(0) if m else None


def display_title(toc_heading, body_heading, names):
    """回傳 (函題, {原名: 顯示名})。"""
    ref = body_heading if body_heading and body_heading.replace(' ', '') == (toc_heading or '').replace(' ', '') else None
    def fix(x):
        y = respace_name(x, ref) if ref else None
        return cjk_latin_space(y or (camel_space(x) if re.search(r'[a-z][A-Z]|[A-Z]\.[A-Za-z]|&', x or '') else x))
    title = cjk_latin_space(ref) if ref else cjk_latin_space(camel_space(toc_heading) if re.search(r'[a-z][A-Z]|[A-Z]\.[A-Za-z]|&', toc_heading or '') else toc_heading)
    return title, {n: fix(n) for n in names if n}


# ---------- 英文人名的標記範圍（2026-12-08） ----------
RE_INITIALS_BEFORE = re.compile(r'(?:(?<![A-Za-z])[A-Z][a-z]+[ ]+)?(?:(?<![A-Za-z])[A-Z]\.[ ]?){1,3}$')
TITLE_WORDS = {'Professor', 'Prof', 'Mr', 'Mrs', 'Miss', 'Dr', 'Dear', 'Sir', 'Messrs', 'Director', 'Monsieur', 'Madame', 'Herr'}


def extend_latin_name(t, a):
    """英文人名前緊接的首字母縮寫（L.C. Goodrich、Mr.C. W. Bishop 的「C. W. 」）與其前的名（Carl W. Bishop 的「Carl 」）併入人名區間；
    頭銜（Professor、Dr.、Mr.）不併入。回傳新的起點。"""
    m = RE_INITIALS_BEFORE.search(t[:a])
    if not m:
        return a
    s = t[m.start():a]
    first = re.match(r'([A-Z][a-z]+)[ ]+', s)
    if first and first.group(1) in TITLE_WORDS:
        s2 = s[first.end():]
        return a - len(s2)
    return m.start()


# ---------- 漢字間的半形空格分類（2026-12-08） ----------
# 凡例第六條：書信內的敬稱，空一字或抬頭者一律空一字。文字層保留空格，另以 standoff 標註分類，前端據以渲染，不刪空格也不改全形。
RE_HAN_SPACE = re.compile(r'(?<=[一-鿿]) (?=[一-鿿])')
HONOR_START = set('兄先貴尊惠示鈞公鑒賜命台師夫院部所蔣朱蔡胡委察閱覽裁酌教諒垂允准批執座鈞函電書諭意')
RE_DATE_RIGHT = re.compile(r'^(?:[廿卅一二三四五六七八九十〇\d]{1,4}[年月日]|[一二三四五六七八九十廿卅〇]{1,3}[、，]|中華民國|民國|星期)')


HONOR_LEFT = set('乞承請奉希盼祈敬煩懇望蒙俯惠賜荷叩懇拜敢謹感幸')   # 敬空常接在請託、承受、致謝的動詞之後
HONOR2 = {'兩先', '諸先', '兩兄', '諸兄', '大駕', '大鑒', '大安', '大函', '大示', '大作', '大札', '大著', '大名', '大稿', '大教', '大白', '手書', '手示', '手教',
          '手札', '清覽', '清誨', '清神', '清鑒', '清聽', '查照', '查核', '查閱', '查收', '左右', '興居', '亮察', '斟酌', '考慮', '同意', '日安', '長者', '主席'}


_NAMES = None


def person_names():
    """人物權威檔的中文稱呼（2 到 4 字），供判斷敬空後接的人名。"""
    global _NAMES
    if _NAMES is None:
        from pathlib import Path
        p = Path(__file__).resolve().parents[2] / 'data/materials/register/person-names.tsv'
        _NAMES = set()
        if p.exists():
            for line in p.read_text(encoding='utf-8').split('\n'):
                f = line.split('\t')
                if len(f) > 1 and re.fullmatch(r'[\u4e00-\u9fff]{2,4}', f[1]):
                    _NAMES.add(f[1])
    return _NAMES


def classify_space(t, i):
    """t[i] 為漢字間的半形空格。回傳 honorificSpace、separator 或 spaceUnclassified。
    separator：署名（敬辭結尾）與日期之間，或日期各段之間；honorificSpace：後接指涉收信人或尊者的詞（兄、先生、貴、尊、鈞、示⋯⋯）；其餘不判。"""
    left, right = t[:i], t[i + 1:]
    if RE_DATE_RIGHT.match(right) and (re.search(SIG_END + '$', left) or re.search(r'[年月日]$', left)):
        return 'separator'
    if re.fullmatch(r'[一二三四五六七八九十廿卅]+', left):   # 條列序號與條文之間（「十四　徐炳昶先生」）
        return 'separator'
    names = person_names()
    if left[-1:] and right[:1] and left[-1] + right[0] in names and (len(left) == 1 or left[-2] in '、，：（ '):   # 兩字人名中間的排版對齊空格（劉 復、李 濟）
        return 'nameAlign'
    if right[:1] in HONOR_START or right[:2] in HONOR2 or right[:2] in names or right[:3] in names or (left[-1:] in HONOR_LEFT and not RE_DATE_RIGHT.match(right)):
        return 'honorificSpace'
    return 'spaceUnclassified'
