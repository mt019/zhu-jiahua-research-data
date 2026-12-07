#!/usr/bin/python3
"""《傅斯年遺札》逐函抽典藏號與編者文字，產兩份母本。

讀法：Vision 逐頁辨讀（vision/v{N}.boxes.tsv，由 ocr-fu-yizha-vision.py 產生）為底，
Acrobat 文字層候選（holding-baseline/holding-candidates.tsv，由 extract-fu-yizha-holdings.py
產生）為第二票。裁定寫在 holding-decisions.tsv（人工），每條須反映在產物裡。

產物（進版控）：
  holdings.tsv      每函一列（主號與附件，依函目順序；附件只有看圖裁定一途）：id kind holding old_id raw_vision raw_text support
                    kind：fu 傅斯年檔案、ihp 史語所檔案、zhu 朱家驊檔案、other 其他典藏機構、
                    published 已刊、none 原書未印。holding 為正規化檔號，朱檔寫 301 新號，
                    old_id 接 old-ids-301.tsv 的舊號。
                    support：VT 兩票一致、V1 文字層無可比值而僅 Vision 一票、V 兩票分歧（待裁定）、
                    C 裁定、- 無檔號。
  editor-notes.tsv  《遺札》編者文字逐條：id kind volume pdf_page marker text assign
                    （assign：page-order 依頁內順序、guess 同頁數函而分不出、page-image 依
                    note-attribution.tsv 的看圖判定、in-body／in-note 正文或註內）
                    kind：source（題下「取自／原載」來源註）、footnote（頁尾編號腳註）、
                    inline（正文或來源註內的「（編按：…）」）、supplied（正文【】內編者補字）。text 為 Vision 辨讀，
                    系統性誤讀（傳斯年→傅斯年）已改，其餘未逐字對頁圖。

用法：
  build-fu-yizha-holdings.py            重建兩份產物
  build-fu-yizha-holdings.py --check    只讀進版控的檔，核每主號一列、裁定已反映（接 validate）
"""
import csv, re, sys, collections
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAT = REPO / 'data/materials/fu-sinian-yizha'
VIS = MAT / 'vision'
LET = MAT / 'letters.tsv'
CAND = MAT / 'holding-baseline/holding-candidates.tsv'
DEC = MAT / 'holding-decisions.tsv'
OUT_H = MAT / 'holdings.tsv'
OUT_N = MAT / 'editor-notes.tsv'
OLD = REPO / 'data/derived/archive-usage/old-ids-301.tsv'
CAT = REPO / 'data/derived/archive-usage/catalog-301.jsonl'

FIX = [('傳斯年', '傅斯年'), ('傳孟真', '傅孟真')]   # Vision 系統性誤讀


def tsv(p, raw=False):
    # raw：辨讀文字含半形引號，用預設 quoting 讀會把引號當欄位界、吞掉後面數頁（2026-12-06 查出）
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t',
                               quoting=csv.QUOTE_NONE if raw else csv.QUOTE_MINIMAL))


def write_tsv(p, cols, rows):
    with open(p, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, '') for c in cols])


def fix(s):
    for a, b in FIX:
        s = s.replace(a, b)
    return s


# ---------- 版面 ----------
HEAD = re.compile(r'^[^\w\d]{0,3}\s*(\d{1,4})\s*[•·．.丶]\s*(.*)$')  # 函號前常讀進「：」「- 」
PAGENO = re.compile(r'^[-—一\s]*\d{1,4}[-—一\s]*$')
RUNHEAD = re.compile(r'傅斯年遺札|^[•·\s]*[一二三四五六七八九〇零]+年[•·\s]*$|勘誤')


MARGIN_X1 = 0.115                                   # 版心左緣（正文行首 x0 約 0.12）
SPECK_CHARS = set('：；。，、！？.,\'’"“”-—–•·…|/丶灬 ')


def is_margin_speck(x1, text):
    """版心左緣之外、只由標點與點畫構成的框：裝訂孔與頁邊污點被 Vision 讀成標點（2026-12-08，第 1 卷 PDF 190 的「：」使 #27「廣：東」）。
    含漢字、字母、數字者不剔（腳註註號在左緣，「頌」「日安」是行外的祝頌語）。"""
    t = text.strip()
    return bool(t) and x1 <= MARGIN_X1 and all(c in SPECK_CHARS for c in t)


def load_pages(v):
    pages = collections.defaultdict(list)
    for r in tsv(VIS / f'v{v}.boxes.tsv', raw=True):
        if is_margin_speck(float(r['x1']), r['text']):
            continue
        pages[int(r['pdf_page'])].append(dict(x0=float(r['x0']), y0=float(r['y0']), x1=float(r['x1']),
                                              y1=float(r['y1']), t=r['text']))
    for p in pages:
        pages[p].sort(key=lambda l: (round(l['y0'], 3), l['x0']))
        fix_gap_colons(pages[p])
    return pages


def is_han(c):
    return bool(c) and '\u4e00' <= c[0] <= '\u9fff'


def fix_gap_colons(boxes):
    """框以「：」起頭、其後接漢字：原書該處是一段空白，Vision 把空白切成兩個框並讀成冒號。標點不落行首，行中框首的冒號
    也沒有書寫對象。空白有三種位置：敬空（#29「與：先生」）、署名與日期之間（「學生斯年：五月十五日」）、行首抬頭（#63「薪數：示知」）。
    換成半形空格，分類交給 classify_space。對頁圖抽核 12 處（第 1 卷 PDF 195、222、223、259、265、439、485、503，
    第 2 卷 PDF 162、209，第 3 卷 PDF 152、507）皆為空白。"""
    for b in boxes:
        t = b['t']
        if len(t) > 1 and t[0] == '：' and is_han(t[1]):
            b['t'] = ' ' + t[1:]


def split_page(lines):
    """回傳 (正文行, 腳註行)。頁眉、頁碼剔除。腳註區＝頁底一段行距小於 0.026 的連續行，
    其上有大於 0.033 的空白。"""
    body = [l for l in lines if not (l['y0'] < 0.105 and (RUNHEAD.search(l['t']) or l['y1'] < 0.09))
            and not (l['y0'] > 0.9 and PAGENO.match(l['t']))]
    # 疊在同一行的碎片（註號 *、**）併到同列
    rows = []
    for l in body:
        if rows and abs(l['y0'] - rows[-1][-1]['y0']) < 0.006:
            rows[-1].append(l)
        else:
            rows.append([l])
    # 頁底誤讀的頁碼（「~20-」「-806=」「一：.」「沙」）與讀成「—」的註線：不剔除時，頁尾行距判準從這一行起算就斷了，
    # 整個腳註區落入正文（2026-12-07 查出）
    while rows and is_pageno_noise(rows[-1]):
        rows.pop()
    rows = [r for r in rows if not (r[0]['y0'] > 0.6 and RULE_LINE.match(rowtext(r)))]
    if len(rows) < 2:
        return rows, [], []
    def gap(j):
        return rows[j][0]['y0'] - rows[j - 1][0]['y0']
    def extend_up(k):
        # 腳註區首條與下一條之間行距較寬（漏讀一行）時，帶註號的上一行也是註（第 2 卷 PDF 526）
        while k > 1 and rows[k - 1][0]['y0'] > 0.7 and gap(k) < 0.05 and NOTE_MARKED.match(rowtext(rows[k - 1])):
            k -= 1
        return k
    # 頁底一段行距小於 0.0285 的連續行（腳註行距約 0.021，帶上標註號的行可到 0.027；正文約 0.031；字高各頁不一，不用）
    j = len(rows) - 1
    while j > 1 and gap(j) < 0.0285:
        j -= 1
    # 單行或多行，腳註區第一行須帶註號或編者用語；往下找第一個像註的行
    for k in range(j, len(rows)):
        if NOTE_LIKE.match(rowtext(rows[k])):
            if k > j and gap(j) > 0.04:   # 上一頁腳註跨頁的接續行（2026-12-06 第 1 卷 p93）
                return rows[:j], rows[j:], []
            k = extend_up(k)
            return rows[:k], rows[k:], []
    # 腳註行距偶有 0.0285 以上（Vision 把一行拆成兩列）：取頁下部一個大空白之後、像註的行，其下行距都不到正文行距
    for k in range(len(rows) - 1, 0, -1):
        if rows[k][0]['y0'] < 0.7:
            break
        if gap(k) >= 0.04 and NOTE_LIKE.match(rowtext(rows[k])) and all(gap(i) < 0.034 for i in range(k + 1, len(rows))):
            return rows[:k], rows[k:], []
    if j < len(rows) and gap(j) > 0.034:   # 正文行距約 0.031；第 1 卷 p91 接續行隔 0.038
        return rows[:j], [], rows[j:]   # 只有接續行、沒有新註（第 1 卷 p91）；由 segment 依上一條註是否斷句決定收不收
    return rows, [], []


RULE_LINE = re.compile(r'^[—_－─]+$')
HAN_NOT_ONE = re.compile(r'[\u4e00-\u9fff]')


def is_pageno_noise(r):
    """頁底的頁碼誤讀：y0 > 0.9、去空白後至多 8 字、「一」以外的漢字至多一個、行首在左右邊界之外（頁碼置中或貼邊）。
    腳註接續行行首在版心左緣（x0 約 0.06–0.25），不會被當成頁碼。"""
    t = re.sub(r'\s', '', rowtext(r))
    x0 = min(l['x0'] for l in r)
    return (r[0]['y0'] > 0.9 and 0 < len(t) <= 8 and len(HAN_NOT_ONE.findall(t.replace('一', ''))) <= 1
            and (x0 > 0.35 or x0 < 0.05))


def rowtext(r):
    return ''.join(l['t'] for l in sorted(r, key=lambda l: l['x0']))


# 編者用語：腳註區首行、並排短註切分、公開投影「正文不得以註號加編者用語開段」共用這一份
NOTE_TERMS = ('原載|取自|編按|编按|行首|行間|行旁|頁首|頁旁|頁末|頁尾|文末|信末|函末|眉批|此處|原件|本函|收發|又載'
              '|原稿|原信|抄者註|繕稿者註|抄件|本附件|行末|頁未|附頁|首頁|反頁|正面寫|背面寫|[「『][^」』]{1,40}[」』]當作')   # 原稿起 2026-12-07 補：漏判時腳註行落入正文或黏到前一頁的註；頁未為頁末之誤讀
# 「頁末收發註記」一類格式用語的誤讀：頁讀作貢、真、頂、項、須，末首旁讀作求、本、未、木。只在其後接註的種類時認，免得正文行首的「真本」「項目」誤入
FORM_MIS = r'[\u4e00-\u9fff][末首尾旁眉求本未木](?:收發|自註|附註|註記|批示|簽註|[\u4e00-\u9fff]{1,4}(?:附註|批示|簽註))'
FORM_BASE = FORM_MIS   # 頁末收發註記一類格式用語（含誤讀），並排註切分用
FORM_MIS = FORM_BASE + r'|附[\u4e00-\u9fff][^，。]{0,3}(?:註記|批示)|[\u4e00-\u9fff]{2,4}簽註[：:]'   # 附頁註記；「陳寅恪簽註：」「李濟簽註：」（2026-12-08：頁底註以人名起首而漏讀）
NOTE_LIKE = re.compile(rf'^\s*([Il|丨](?=編按)|[*＊•·．.洫，,\'‘’"“”「]+\s*|\d{{1,2}}\s*[、]?\s*)?({NOTE_TERMS}|{FORM_MIS}|.{{0,8}}提供)')  # 頁末附註等 2026-12-06 抽查補
NOTE_MARKED = re.compile(rf'^\s*([*＊•·\'‘’"“”「]+\s*|\d{{1,2}}\s*[、]?\s*)({NOTE_TERMS}|{FORM_MIS})')   # 帶註號的註首行
SRC = re.compile(r'^.{0,4}(原載|取自|本函|此函)|^.{0,12}提供')  # 星號常讀成「洫*」「'」
HOLD_START = re.compile(r'^\s*([）)]|[（(]\s*(暫繫|\d{4})|[檔擋]?號\s*[:：]|(I{1,3}|IV|V)\s*[:：]|[元李昆補考京台雜]\d|朱\s*[-－])')
BACKMATTER = re.compile(r'^\W{0,3}(書信關係人名稱對照表|收（發）信方及書信編號索引|收\(發\)信方及書信編號索引)')
LONE_MARK = re.compile(r'^\s*\d{1,2}\s*[、，,.]?\s*$')
CONT_HDR = re.compile(r'[續讀境繽績賡]前頁[註主注性]\s*')   # 跨頁續註的小字標頭「續前頁註」，Vision 讀成境前頁主、續前頁性、繽前頁註（2026-12-08，第 2 卷 PDF 96 頁圖）
FN_START = re.compile(r'^\s*([*＊•·．.洫]+|\d{1,2}\s)')


def footnote_blocks(frows):
    """腳註行併成條：行首為註號（*、•、數字）且縮排在左者開新條，其餘接上一條。"""
    if not frows:
        return []
    left = min(r[0]['x0'] for r in frows)
    out = []
    lone = False
    for r in frows:
        t = rowtext(r)
        x = min(l['x0'] for l in r)
        if LONE_MARK.match(t):   # 註號單獨成一行（「2、」），註文在下一行（第 1 卷 PDF 430 陳寅恪簽註）
            out.append(re.sub(r'\D', '', t))
            lone = True
            continue
        if not out or (x < left + 0.012 and (FN_START.match(t) or NOTE_LIKE.match(t))):
            out.append(t)
            lone = False
        elif lone:
            out[-1] += t
            lone = False
        else:
            out[-1] += t
    return out


SPLIT_AT = re.compile(r'(?<=[。」）)！？])\s*(?=(?:\d{1,2}|[^\w\s」』）)。，、（(]{1,2}|[二三四])?\s*(?:編按|编按|行首|行間|行旁|頁首|頁末|頁旁|頁尾|眉批|此處|附頁|首頁|反頁|手稿本行首|手稿本頁首|原載|取自|編接))|(?<=[。」）)！？])\s*(?=\d{1,2}\s*(?:本函|收發|原件))|(?<=[。」）)！？])\s*(?=(?:\d{1,2}|[*＊\x27’‘"“”])\s*(?:原稿|抄者註|繕稿者註))|(?<=[。」])[、，]\s*(?=[\u4e00-\u9fff]{2,3}簽註[：:]「)|(?<=[。」）)！？°])(?![。，、；」』）])\s*(?=[*＊\x27’‘"“”•^]?[了丁\d]?\s*(?:'+FORM_BASE+'|附[\u4e00-\u9fff][^，。]{0,3}(?:註記|批示)))')   # 末一組 2026-12-08 補：並排兩條註，後一條的註號誤讀成「了」「^」，或格式用語誤讀（頁求收發註記）   # 末一組 2026-12-07 補，須帶註號


def split_merged(b):
    """同一行並排的兩條短註（「2編按：…。3編按：…」）切開（2026-12-06 歸屬抽查查出）。"""
    return [x for x in SPLIT_AT.split(b) if x.strip()]


def note_key(volume, pdf_page, text):
    """歸屬表的鍵：卷、頁、註文前 12 個漢字（不受列號與重建影響）。"""
    return (str(volume), str(pdf_page), ''.join(re.findall(r'[\u4e00-\u9fff]', text))[:12])


# ---------- 逐卷切函 ----------
def segment(v, letters_v):
    """依函題行把一卷的正文切成逐函段落；回傳 {主號: dict(head, body, notes[])}。"""
    pages = load_pages(v)
    want = {int(r['no']): r for r in letters_v if r['seq'] == '0'}
    by_no = {}
    cur = None
    first = min(int(r['pdf_page']) for r in want.values())
    for p in sorted(pages):
        if p < first - 1:
            continue
        brows, frows, crows = split_page(pages[p])
        if crows:
            if cur and cur['notes'] and not re.search(r'[。」）』]$', cur['notes'][-1]['text'].strip()):
                ct = ''.join(rowtext(r) for r in crows)
                ct = re.sub(r'^\S{0,4}頁\S{0,3}\s+', '', ct)   # 原書「續前頁註」標記（常誤讀）
                cur['notes'][-1]['text'] += ct
                cur['notes'][-1]['cont'] = p
            else:
                brows = brows + crows
        started = []
        cont_above = False   # 本頁第一個函題之上有前一函的正文
        i = 0
        while i < len(brows):
            t = rowtext(brows[i])
            if BACKMATTER.match(t):   # 書末對照表、索引：最後一函到此為止（2026-12-06 #1286 正文併入對照表）
                cur = None
                break
            m = HEAD.match(t)
            n = int(m.group(1)) if m else None
            exp = int(want[n]['pdf_page']) if n in want else None
            if n in want and n not in by_no and (exp - 1 <= p <= exp + 1 or (cur and n == cur['no'] + 1 and p >= cur['p'])):
                # 函題可排在前一頁底；目次頁碼印錯時（#174、#1286）以「緊接前一函的下一號」認
                head = t
                # 函題折行：下一行縮排較深且不是正文起頭（稱謂＋冒號）時併入
                while i + 1 < len(brows):
                    nt = rowtext(brows[i + 1])
                    unclosed = head.count('（') + head.count('(') > head.count('）') + head.count(')')
                    if re.search(r'([-－]|[檔擋元李昆補考京台雜]|號\s*[：:]|[IV]\s*[:：])\s*$', head) or unclosed or '（' not in head or HOLD_START.match(nt):
                        head += nt
                        i += 1
                    else:
                        break
                cur = dict(no=n, head=fix(head), body=[], notes=[], v=v, p=p)
                by_no[n] = cur
                started.append(cur)
            elif cur:
                cur['body'].append((p, t))
                if not started:
                    cont_above = True
            i += 1
        blocks = [x for b in footnote_blocks(frows) for x in split_merged(fix(b))]
        # 跨頁接續：上一條註已斷句、本頁首條帶數字註號者是新註（2026-12-07：第 1 卷 PDF 103「1傅文連載於…」曾黏到前頁）
        if (blocks and not NOTE_LIKE.match(blocks[0]) and cur and cur['notes']
                and not (re.match(r'^\s*\d{1,2}\s*[\u4e00-\u9fff《〈「]', blocks[0])
                         and re.search(r'[。」）』]$', cur['notes'][-1]['text'].strip()))):
            cur['notes'][-1]['text'] += blocks.pop(0)   # 跨頁接續
            cur['notes'][-1]['cont'] = p
        blocks = [b for b in blocks if len(re.sub(r'[\W\d_]', '', b)) >= 3]
        src = [b for b in blocks if SRC.match(b)]
        num = [b for b in blocks if not SRC.match(b)]
        # 來源註依序配給本頁起頭的函；多出的配給最後一函並標記
        # 題下註標在函題未印檔號的函上；同頁數函時只在這些函裡依序配
        unmarked = [c for c in started if not re.search(r'[檔擋]\W{0,3}號', c['head'])] or started
        for k, b in enumerate(src):
            tgt = unmarked[k] if k < len(unmarked) else (unmarked[-1] if unmarked else cur)
            if tgt:
                tgt['notes'].append(dict(kind='source', p=p, text=b, guess=k >= len(unmarked)))
        for b in num:
            if cur:
                cur['notes'].append(dict(kind='footnote', p=p, text=b,
                                         guess=len(started) > 1 or (bool(started) and cont_above)))
    return by_no


# ---------- 典藏號 ----------
ROMAN = {'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5}
FU = re.compile(r'(I{1,3}|IV|V)\s*[:：]\s*(\d+[a-d]?(?:-\d+)?)')
FU_LOOSE = re.compile(r'(?<![\dA-Za-z])([I1l|]{1,3}|[I1l|]V|V)\s*[:：]\s*(\d+[a-d]?(?:-\d+)?)')
IHP = re.compile(r'([元李昆補考京台雜])\s*(\d+(?:-\d+)*[a-d]?)')
ZHU = re.compile(r'朱\s*[-－—]\s*(\d{2})\s*[-－—]\s*(\d{3})(?:\s*[-－—]?\s*(pp?\.\s*[\d\-]+))?', re.I)  # Vision 印 Pp.／PP.


def holding_from(head, notes):
    """回傳 (kind, holding, raw)。函題的「檔號：」優先；其次來源註。"""
    m = re.search(r'[檔擋]\W{0,3}號\s*[：:]\s*(.*)$', head)
    if m:
        raw = m.group(1).strip()
        items = []
        for x in re.split(r'[、,，;；]', raw):
            x = x.strip()
            if not x:
                continue
            z = ZHU.search(x)
            f = FU.search(x)
            if not f:
                fl = FU_LOOSE.search(x)   # Vision 把 I 讀成 1、l
                if fl:
                    f = re.match(r'(.*)\s*[:：]\s*(.*)', re.sub(r'[1l|]', 'I', fl.group(1)) + ':' + fl.group(2))
            h = IHP.search(x)
            if z:
                pp = re.sub(r'\s', '', z.group(3)).lower() if z.group(3) else ''
                items.append(('zhu', f'301-01-{z.group(1)}-{z.group(2)}' + (f';{pp}' if pp else '')))
            elif f:
                items.append(('fu', f'{f.group(1)}:{f.group(2)}'))
            elif h:
                items.append(('ihp', f'{h.group(1)}{h.group(2)}'))
            else:
                items.append(('?', x))
        good = [i for i in items if i[0] != '?']
        if good:
            return good[0][0], ','.join(i[1] for i in good), raw
        if items:
            return '?', ','.join(i[1] for i in items), raw
    for n in notes:
        if n['kind'] != 'source':
            continue
        t = re.sub(r'\s+', '', n['text'])
        z = ZHU.search(t)
        if '朱家' in t and '檔案' in t:
            if z:
                pp = re.sub(r'\s', '', z.group(3)).lower() if z.group(3) else ''
                return 'zhu', f'301-01-{z.group(1)}-{z.group(2)}' + (f';{pp}' if pp else ''), t
            return 'zhu', '', t
        if re.search(r'[檔擋]\W{0,3}號', t) and not re.search(r'取自|朱家', t):
            k, h, _ = holding_from('檔號：' + '、'.join(re.findall(r'[檔擋]\W{0,3}號[：:]([^）)，,]*)', t)), [])
            if h:
                return k, h, t
        if '取自' in t:
            m = re.search(r'號[：:]([^）)]*)', t)
            h = m.group(1) if m else ''
            h = re.sub(r'[-－;；]\s*(p{1,2})\.', lambda x: ';' + x.group(1).lower() + '.', h, flags=re.I)
            return 'other', h, t
        if '原載' in t or '提供' in t:
            return 'published', '', t
    return 'none', '', ''


KIND_T = {'fu': 'fu', 'ihp': 'ihp', 'zhu-numbered': 'zhu', 'zhu-unnumbered': 'zhu', 'other-archive': 'other',
          'published': 'published', 'none': 'none'}


def norm_cmp(s):
    return re.sub(r'\s', '', s).lower()


def build():
    letters = tsv(LET)
    cand = {r['id']: r for r in tsv(CAND)}
    dec = {r['id']: r for r in tsv(DEC)} if DEC.exists() else {}
    old = {r['id']: r['oldId'] for r in tsv(OLD)}
    H, N = [], []
    stats = collections.Counter()
    vols = [v for v in (1, 2, 3) if (VIS / f'v{v}.boxes.tsv').exists()]
    if vols != [1, 2, 3]:
        print(f'注意：只有第 {vols} 卷有 Vision 辨讀，產物不完整，--check 不會過')
    for v in vols:
        lv = [r for r in letters if r['volume'] == str(v)]
        seg = segment(v, lv)
        for r in lv:
            if r['seq'] != '0':
                continue
            s = seg.get(int(r['no']))
            if not s:
                kind, hold, raw = 'none', '', ''
                stats['heading-not-found'] += 1
            else:
                kind, hold, raw = holding_from(s['head'], s['notes'])
            c = cand.get(r['id'], {})
            ck = KIND_T.get(c.get('kind', ''), '')
            cn = (c.get('normalized') or '').split(' | ')[0]
            if r['id'] in dec:
                d = dec[r['id']]
                kind, hold, sup = d['kind'], d['holding'], 'C'
            elif kind == 'none':
                sup = '-'
            elif ck == kind and norm_cmp(cn) == norm_cmp(hold):
                sup = 'VT'
            elif not re.search(r'\d', cn) and (kind in ('published', 'other', 'zhu') and not hold or ck in ('', 'none')):
                sup = 'V1'   # 文字層無可比的值（空白或亂碼），僅 Vision 一票
            else:
                sup = 'V'
            zm = re.search(r'301-01-\d{2}-\d{3}', hold)   # 傅檔與朱檔並列時也接舊號
            vol_id = zm.group(0) if zm else ''
            H.append(dict(id=r['id'], kind=kind, holding=hold, old_id=old.get(vol_id, ''),
                          raw_vision=re.sub(r'\s+', ' ', raw)[:200], raw_text=re.sub(r'\s+', ' ', c.get('raw', ''))[:200],
                          support=sup, segmented='1' if s else '0'))
            stats[sup] += 1
            if not s:
                continue
            for n in s['notes']:
                N.append(dict(id=r['id'], kind=n['kind'], volume=v, pdf_page=n['p'],
                              marker=(re.match(r'^\s*(\d{1,2}|[*＊•·．.洫，\'‘’"“”]+|[了丁^Il|丨](?=[頁貢真頂項須页編])|「(?=編按|[頁貢真首]|行首|行末|附|反頁|段首|此處|原稿))', n['text']) or [''])[0].strip(),
                              text=CONT_HDR.sub('', re.sub(r'^\s*(\d{1,2}[、]?|[*＊•·．.洫，\'‘’"“”]+|[了丁^Il|丨](?=[頁貢真頂項須页編])|「(?=編按|[頁貢真首]|行首|行末|附|反頁|段首|此處|原稿))\s*', '', n['text'])),
                              assign='guess' if n.get('guess') else 'page-order'))
                for m in re.finditer(r'（編按[：:](.*?)）', n['text']):
                    N.append(dict(id=r['id'], kind='inline', volume=v, pdf_page=n['p'], marker='',
                                  text=m.group(1), assign='in-note'))
            body = ''.join(t for _, t in s['body'])
            pg = [p for p, _ in s['body']]
            for m in re.finditer(r'【([^】]{1,12})】', fix(body)):   # 編者補字（2026-12-06 抽查補）
                N.append(dict(id=r['id'], kind='supplied', volume=v, pdf_page=pg[0] if pg else s['p'], marker='',
                              text=m.group(1), assign='in-body'))
            for m in re.finditer(r'（編按[：:](.*?)）', fix(body)):
                N.append(dict(id=r['id'], kind='inline', volume=v, pdf_page=pg[0] if pg else s['p'], marker='',
                              text=m.group(1), assign='in-body'))
    # 附件：典藏號只由看圖裁定（holding-decisions.tsv）而來；依函目順序插在主號之後
    order = [r['id'] for r in letters]
    hm = {x['id']: x for x in H}
    for r in letters:
        if r['seq'] == '0':
            continue
        d = dec.get(r['id'])
        zm = re.search(r'301-01-\d{2}-\d{3}', d['holding']) if d else None
        hm[r['id']] = dict(id=r['id'], kind=d['kind'] if d else '', holding=d['holding'] if d else '',
                           old_id=old.get(zm.group(0), '') if zm else '', raw_vision='', raw_text='',
                           support='C' if d else 'pending', segmented='')
    H = [hm[i] for i in order]
    write_tsv(OUT_H, ['id', 'kind', 'holding', 'old_id', 'raw_vision', 'raw_text', 'support', 'segmented'], H)
    ATT = MAT / 'note-attribution.tsv'
    if ATT.exists():
        # nth 欄：同頁有數條註的鍵相同（兩條「頁末收發註記：「廿一年十二月十七日」」）時，標第幾條（依頁內抽取次序，1 起）；
        # 空白者套用全部同鍵的註（2026-12-08 前的舊列，同鍵者全歸一函而錯歸，#265／#266）
        att = {(r['volume'], r['pdf_page'], r['key'], r.get('nth') or ''): r['letter_id'] for r in tsv(ATT)}
        seen = collections.Counter()
        for n in N:
            k = note_key(n['volume'], n['pdf_page'], n['text'])
            seen[k] += 1
            hit = att.get(k + (str(seen[k]),)) or att.get(k + ('',))
            if hit:
                n['id'], n['assign'] = hit, 'page-image'
    write_tsv(OUT_N, ['id', 'kind', 'volume', 'pdf_page', 'marker', 'text', 'assign'], N)
    print('holdings', len(H), dict(stats), collections.Counter(h['kind'] for h in H))
    print('notes', len(N), collections.Counter(n['kind'] for n in N), collections.Counter(n['assign'] for n in N))


def check():
    letters = tsv(LET)
    H = tsv(OUT_H)
    errs = []
    allids = [r['id'] for r in letters]
    hid = [h['id'] for h in H]
    if hid != allids:
        errs.append(f'holdings.tsv 與 letters.tsv 的 id 不一致：缺 {sorted(set(allids) - set(hid))[:10]}，'
                    f'多 {sorted(set(hid) - set(allids))[:10]}')
    pend = [h['id'] for h in H if h['support'] == 'pending']
    if pend:
        errs.append(f'附件未裁定：{pend[:10]}')
    hm = {h['id']: h for h in H}
    if DEC.exists():
        for d in tsv(DEC):
            h = hm.get(d['id'])
            if not h or h['kind'] != d['kind'] or h['holding'] != d['holding'] or h['support'] != 'C':
                errs.append(f'裁定 {d["id"]} 未反映')
    import json
    cat = {json.loads(l)['id'] for l in open(CAT, encoding='utf-8')}
    for h in H:
        zm = re.search(r'301-01-\d{2}-\d{3}', h['holding'])
        if zm:
            vol = zm.group(0)
            if vol not in cat:
                errs.append(f'{h["id"]} 朱檔 {vol} 不在近史所詳目')
            if not h['old_id']:
                errs.append(f'{h["id"]} 朱檔 {vol} 無舊號')
        if h['kind'] not in ('fu', 'ihp', 'zhu', 'other', 'published', 'none', '?'):
            errs.append(f'{h["id"]} kind 不明：{h["kind"]}')
    NT = tsv(OUT_N)
    g = [n['id'] for n in NT if n['assign'] == 'guess']
    if g:
        errs.append(f'editor-notes.tsv 有 {len(g)} 條歸屬未判（guess）：{g[:10]}')
    ATT = MAT / 'note-attribution.tsv'
    if ATT.exists():
        keys = {note_key(n['volume'], n['pdf_page'], n['text']) for n in NT}
        stale = [r for r in tsv(ATT) if (r['volume'], r['pdf_page'], r['key']) not in keys]
        # 同頁同鍵的註（註文前 12 個漢字相同）必須逐條登 nth；空白 nth 會把它們全歸一函（#265／#266 的成因）
        cnt = collections.Counter(note_key(n['volume'], n['pdf_page'], n['text']) for n in NT if n['kind'] in ('footnote', 'source'))
        rows_by = collections.defaultdict(list)
        for r in tsv(ATT):
            rows_by[(r['volume'], r['pdf_page'], r['key'])].append(r.get('nth') or '')
        for k, c in cnt.items():
            if c > 1 and k in rows_by and (not all(rows_by[k]) or len(rows_by[k]) < c):
                errs.append(f'note-attribution.tsv：{k[0]} 卷 PDF {k[1]} 有 {c} 條註的鍵相同（{k[2]}），歸屬須逐條登 nth（1 起）')
        if stale:   # 抽取規則改動後鍵對不上，看圖判定會靜默失效
            errs.append(f'note-attribution.tsv 有 {len(stale)} 個鍵對不到任何註：{[(r["pdf_page"], r["key"]) for r in stale[:5]]}')
    for e in errs[:30]:
        print('✗', e)
    print(f'holdings --check：{len(H)} 列，錯 {len(errs)}')
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    check() if '--check' in sys.argv else build()
