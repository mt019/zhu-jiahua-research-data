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
  build-fu-yizha-public.py --check   只讀進版控的產物，核列數、鍵、標註、檢索語料、譯文層（接 validate）

譯文層：另讀 data/materials/fu-sinian-yizha/translations/v*.tsv（欄 letter、idx、src_sha1、zh、note），
按函號與段序在該段加 tr:{zh, by, ann?}；格式見 README「譯文層」節。缺卷的檔照常跳過。
"""
import csv, hashlib, importlib.util, json, re, sys, collections, os
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fu_yizha_text as T  # noqa: E402
import fu_yizha_persons as FP  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MAT = REPO / 'data/materials/fu-sinian-yizha'
OUT = REPO / 'data/processed/fu-yizha'
SUBJECTS = REPO / 'data/derived/subjects.json'
TOPICS = MAT / 'letter-topics.tsv'
VARIANTS = Path(os.environ.get('HOME', '')) / '.claude/skills/cjk-print-ocr/variants.tsv'

BANNED_KEYS = ['support', 'raw_vision', 'raw_text', 'assign', 'confidence', 'basis', 'mention_gist',
               'evidence', 'evidence_found', 'segmented', 'pdf_page', 'pdfPage', 'breaks']
BANNED_WORDS = ['agent', 'sonnet', 'haiku', '本倉', '資料層', '快照', '前端', '待站主', '/Users/', 'scratchpad',
                'GCV', 'TODO']   # 函文含英文（guessed、vision），英文字不列

# 段落標註型別：型別 → 必備屬性（start、end 之外）。新增型別只在這裡登記一處。
ANN_TYPES = {
    'pageBreak': {'page': (int, type(None))},          # 零寬；自此字元起為該書頁
    'noteRef': {'note': (int,)},                       # 零寬；註號插在此位置之前；note 為本函 editorNotes 序（0 起）
    'person': {'form': (str,)},                        # 人物稱呼區間；id（人物權威檔 P 號）或 candidates（未判定的候選），可帶 ambiguous: true
    'supplied': {},                                    # 編者補字：區間含【】括號（凡例十）；role 可為 cable（緊接電報號碼數字之後）、label（表圖標籤）
    'honorificSpace': {},                              # 漢字間半形空格：敬空或抬頭（凡例第六條），區間為該空格
    'separator': {},                                   # 漢字間半形空格：署名與日期、日期各段之間的分隔
    'nameAlign': {},                                   # 漢字間半形空格：兩字人名中間的排版對齊空格（「劉 復」「李 濟」），文字層照留
    'spaceUnclassified': {},                           # 漢字間半形空格：規則判不出
    'dateCode': {'day': (int,)},                       # 電報末單字日期（韻目代日），區間為該字，day 為日（1–31）
    'attachmentHeading': {'id': (str,)},               # 整段為附件題，id 為附件函號（如 624-1）
}

# 非英文段尾「標點＋1 到 2 位數字」：註號殘留的形狀。以下各函段尾的數字是真數字（表格、頁碼索引）或已知漏抽，逐函登記，其餘一律報錯
TAIL_DIGIT_OK = {
    '289': '月份百分比表', '545': '金文著錄索引頁碼', '891': '帳表', '1083': '薪俸算式', '1118': '帳表',
    '1244': '帳表', '937': '表列', '961': '年表列',
    '1085': '段 4 句末「1」為本頁註 1，該頁腳註漏抽一條（第 3 卷 PDF 442–443），待核',
}
# 英文段中字母、數字、句點、右括號後緊接撇號而其後不是字母：註號（上標）的殘形。下列各函的撇號經頁圖確認為英文撇號或引號，照留
EN_APOS_OK = {'171': '法文 L\' Art', '202': '引號收尾', '247': 'Noulens\' 所有格', '372': '法文 d\' echange', '1065': 'Peoples\' 所有格'}
RE_EN_APOS_NOTE = re.compile(r"(?<=[A-Za-z0-9\)\.：:])['’`´](?![A-Za-z])")
# 連續兩個標點（「。！」「，，」「：？」）：多為上標註號讀成標點或敬空處多讀的標點，建置時已接成註號或刪去。下列各函所餘者，
# 頁圖為原書排印（！！！強調、表格、括註）或尚未對圖，逐函登記，其餘一律報錯
PUNCT_PAIR_OK = {
    '17': '「（！！！）」原書排印', '29': '「好！！」待核圖', '30': '「，！—」待核圖', '54': '「成功：。」頁圖有小點，待核',
    '123': '「！？」待核圖', '321': '「三、？」待核圖', '342': '「！：」待核圖', '566': '「！！！」強調', '612': '行首「、」待核', '693': '行首「、」待核',
    '978': '行首「、」待核', '1083': '「，？」待核圖', '1131': '「！！！」強調', '1136': '「！！！」強調', '1217': '「！！！」強調',
    '1279': '表格與雜訊', '891': '表格', '1118': '表格', '289': '表格', '545': '表格', '1117': '表格',
}
RE_PUNCT_PAIR = re.compile(r'[。，、；：！？][。，、；：！？]')
# 漢字之間的冒號：稱謂、「如下：」、附件標號等是正常用法；原書空白（敬空、署名與日期之間）被 Vision 讀成冒號者，
# 後接敬語（先生、兄、公、鈞座、賜、示、鑒⋯⋯）或日期，或前接請託與承受動詞（與、請、希、承、荷、經）。電報稿收件人之後的冒號、
# 「答語：」類屬正常用法，逐函登記（2026-12-08，對頁圖）。
RE_GAP_COLON = re.compile(r'(?:(?<=[\u4e00-\u9fff])(?<![兄鑒右生下席長座台嫂覽云曰說謂希])：(?=先生|兄|公之|鈞|尊|賜|示|鑒|察|酌|貴|惠|院備|大學院|蔡先生|到會|寄下|兩先生))'
                          r'|(?:(?<=[與請承倘荷經敬包])：(?=[\u4e00-\u9fff]))'
                          r'|(?:(?<=斯年)：(?=[\d一二三四五六七八九十廿卅]))|(?:(?<=[上啟])：(?=[\d一二三四五六七八九十廿卅]+[年月日]))')
GAP_COLON_OK = {'93': '電報稿收件人之後', '319': '電報稿收件人之後', '583': '電報稿收件人之後', '808': '電報稿收件人之後',
                '894': '「弟答語：」引述', '979': '「憶及：」引述', '1112': '電報稿收件人之後'}
RE_TAIL_DIGIT = re.compile(r'[。，、；：！？」』）.,)]\s*\d{1,2}$')
# 編者常用語中「頁」的辨讀錯：頁末、頁首、附頁等，頁讀作貢、真、直、頂、項、須，末首讀作求、未、本、木
RE_PAGE_MISREAD = re.compile(
    r'(?<![\u4e00-\u9fff])[貢真直頂項須][末首尾旁眉](?=[\u4e00-\u9fff]{0,4}(?:收發|自註|附註|批示|簽註|批註|註記))'
    r'|(?<![\u4e00-\u9fff])頁[求未本木](?=[\u4e00-\u9fff]{0,4}(?:收發|自註|附註|批示|簽註|批註|註記))'
    r'|附[貢真直頂項須]註記')
# 逐行提綱、題名頁：每行是原書獨立一行，段落帶 layout: 'lines'（函號 → 段序起訖，含兩端）。前端照行排版，不併成一段
LINES_LAYOUT = {'115': (4, 15)}
# 圈號與圈字母（原書印㊀㊁㊂㊃㊄與ⓐⓑⓒⓓⓔ；公開投影一律寫 ①②③④⑤ 與 ⓐⓑⓒⓓⓔ）。Vision 把圈號讀成 日月旦四安白〇回 與 @©◎®＠bD，建置前須改正。
# 下列函的符號經頁圖確認不是圈號（原書印雙圈、脚註記號、帳目項），逐函登記
CIRC_SYM_OK = {'32': '「〈中◎子民兔生央研究院」行內雜訊，待核圖', '38': '段末「◎」待核圖', '955': '原書印雙圈「◎暫加薪」', '19': '行首圈甲（原書排印），無對應字元，待核', '1232': '脚註字母記號與「口＠」缺字', '1118': '帳目 D 項、@ 為金額符號'}
RE_CIRC_SYM = re.compile(r'(?<=[\u4e00-\u9fff，；：、。）（」])\s?[@©◎®＠]|[@©◎®＠]\s?(?=[\u4e00-\u9fff])|(?:(?<=[，；：、。）（])|^)[bBDd](?=[\u4e00-\u9fff])')
CIRC_MISREAD = {1: '日〇白', 2: '月白〇', 3: '旦', 4: '四囚', 5: '安'}
RE_CIRC_POS = r'(?:(?<=[：；，。）（、」…])|^)'
LINES_CHECK_DUMMY = None
# 單一符號段、三個以上符號連用、稱謂行末與署名日期後的註號殘形（上標註號讀成標點）
RE_SYM3 = re.compile(r'[，。、；：！？\'’"”“]{3,}|[，。、；：！？][—\-]{2,}[，。、；：！？]')
RE_SALUTE_TAIL = re.compile(r'：\s?[！？\'’"]$')
RE_SIG_TAIL = re.compile(r'(?:[年月日]|敬上|謹上|敬啟|謹啟|頓首|拜上|手啟|斯年)\s?[？！—\'’"]$')
SYM_OK = {'398': '單獨「。」段待核圖', '415': '「弟斯年！」待核圖', '418': '日期後「？」待核圖', '449': '「弟斯年！」待核圖', '1059': '日期後「！」待核圖',
          '1153': '日期後「！」待核圖', '1212': '「傅斯年！」待核圖', '1233': '單獨符號段待核圖', '1251': '單獨「~」段待核圖', '1275': '單獨「~」段待核圖'}
SUPPLIED_REG = MAT / 'supplied-registry.tsv'
# 形近字辨讀錯（Vision 系統性誤讀，已對頁圖確認改過者）。正文與編按中不得再出現；原書即如此者（Potassiun、最消、措商）不在此表
CONFUSABLE_BAD = [
    (r'(?<!足)叉', '叉誤讀自又（全書唯一的叉是 #134「足叉」）'),
    (r'句日', '句日應為旬日'), (r'量昏', '量昏應為暈昏'), (r'上月三十七日', '應為二十七日'),
    (r'倚成問題', '倚成應為尚成'), (r'鑄躇', '鑄躇應為躊躇'), (r'司以角另', '應為可以用力'),
    (r'做(?:所|院|處|會)(?!長)', '做所、做院、做處、做會應為敝（偏書小字；做所長、做院長、做校長原書即作做）'),
    (r'女化鬥爭', '應為文化鬥爭'), (r'原入》', '應為《原人》'), (r'先牛', '先牛應為先生'), (r'基少', '應為甚少'),
    (r'交化', '應為文化'), (r'(?<!問)題日', '應為題目'), (r'倚欲', '應為尚欲'), (r'丕生之', '應為平生之'), (r'白病發作', '應為自病發作'),
    (r'全侖所係', '應為生命所係'), (r'民爭愛緊', '應為此事要緊'), (r'囚口', '囚口為方框符號（☒）的辨讀錯'),
    (r'见', '见（簡體）為兄的辨讀錯'), (r'[成功考]續', '成續、功續、考續應為成績、功績、考績'), (r'年之問', '年之問應為年之間'), (r'五月問之', '應為五月間之'), (r'(?<=[，。：、]) 兒', '敬空後的兒為兄的辨讀錯'),
    (r'(?<![江河〇一二三四五六七八九十廿卅])日下(?![午鄉])', '日下應為目下（「六日下三時」「江日下」例外）'),
    (r'未節|未尾|頁未[、，]|清未大|西漢未|信未說|之未每曰|[上五]月未(?:收|認|難)|未後大罵|文未章|未次會|未一次|未一萬', '未應為末（末節、末尾、頁末、月末、清末⋯⋯）'),
    (r'間家', '間家應為闔家'), (r'[）)、]土作', '土作應為工作（列點後）'), (r'謹早', '謹早應為謹呈'), (r'若千', '若千應為若干'), (r'鏊', '鏊理應為整理'),
    (r'把掘', '把掘應為把握'), (r'唔(?![之爲])', '唔應為晤（晤面、快晤；「呫嗶唔之」原書即作唔）'), (r'千上月', '千上月應為于上月'),
    (r'吳熱', '吳熱應為決不熱'), (r'(?<!問)題日|賬日|科日|觸日|日錄', '日應為目（題目、賬目、科目、觸目、目錄）'), (r'秘書兼代行', '祕書兼代行（示旁）'),
    (r'[續讀境繽績賡]前頁[註主注性]', '續前頁註為跨頁續註的小字標頭，不屬註文'),
]

# 檢查上限：正規化後仍殘留者，以 2026-12-06 重建所量為上限，只准減不准增
LIMITS = {'apos_cjk': 7, 'quote_unbalanced_letters': 90,
          'en_paras_min': 900,           # 2026-12-07 重建量得英文段 1,074
          'en_fw_between_latin': 0}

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

# 人物：收發方與正文稱呼都對到人物權威檔（data/materials/register/persons.tsv、person-names.tsv）；比對與判定規則在 fu_yizha_persons.py
# 函電關係網的邊型別（封閉集合）：型別 → (起點種類, 終點種類)
EDGE_TYPES = {
    'sender': ('letter', 'person'), 'recipient': ('letter', 'person'), 'mentioned': ('letter', 'person'),
    'replyTo': ('letter', 'letter'), 'forwards': ('letter', 'letter'), 'encloses': ('letter', 'letter'),
    'heldAt': ('letter', 'holding'), 'topic': ('letter', 'topic'),
}
ZHU_PID = 'P0043'  # 朱家驊，persons.tsv
HOLDING_LABEL = {'fu': '傅斯年檔案', 'ihp': '史語所檔案', 'zhu': '朱家驊檔案', 'other': '其他典藏機構', 'published': '已刊', 'none': '未印典藏號'}
SEARCH_LAYERS = ['title', 'parties', 'persons', 'body', 'translation', 'notes', 'holding']

# 譯文層：翻譯正本在 translations/v<卷>.tsv，建置時併進段落的 tr 欄；原文 t 不動
TRANS = MAT / 'translations'
TR_BY = '本站譯'
TR_COLS = ['letter', 'idx', 'src_sha1', 'zh', 'note']
RE_TR_NOTE = re.compile(r'\[註(\d+)\]')   # 譯文中的註號：N 為原文 noteRef 的 note（editorNotes 的序，0 起）


def tsv(p, raw=False):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t',
                               quoting=csv.QUOTE_NONE if raw else csv.QUOTE_MINIMAL))


def u16len(s):
    return len(s.encode('utf-16-le')) // 2


def sha10(t):
    return hashlib.sha1(t.encode('utf-8')).hexdigest()[:10]


def parse_tr_marks(zh):
    """譯文 → (去掉 [註N] 的正文, [(UTF-16 位置, N)])；位置為註號插入處（零寬，插在該位置之前）。"""
    out, marks, pos, last = [], [], 0, 0
    for m in RE_TR_NOTE.finditer(zh):
        seg = zh[last:m.start()]
        out.append(seg)
        pos += u16len(seg)
        marks.append((pos, int(m.group(1))))
        last = m.end()
    out.append(zh[last:])
    return ''.join(out), marks


def load_translations(tr_dir=None):
    """translations/v*.tsv → ({(函號, 段序): 列}, 錯誤清單)；目錄或卷檔不存在就跳過。"""
    tr_dir = Path(tr_dir) if tr_dir else TRANS
    rows, errs = {}, []
    for p in sorted(tr_dir.glob('v[0-9]*.tsv')):
        with open(p, encoding='utf-8', newline='') as f:
            rd = csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
            if rd.fieldnames != TR_COLS:
                errs.append(f'{p.name} 欄位應為 {TR_COLS}，實為 {rd.fieldnames}')
                continue
            for ln, r in enumerate(rd, 2):
                if None in r or None in r.values() or not r['letter'].strip() or not r['idx'].isdigit():
                    errs.append(f'{p.name} 第 {ln} 列欄數或 letter／idx 不合')
                    continue
                k = (r['letter'], int(r['idx']))
                if k in rows:
                    errs.append(f'{p.name} 第 {ln} 列 {k[0]}/{k[1]} 重複')
                    continue
                r['zh'] = r['zh'].replace('\\n', '\n')
                r['file'] = p.name
                rows[k] = r
    return rows, errs


def tr_object(lid, zh, notes):
    """TSV 的 zh → 公開投影的 tr 物件；[註N] 的 N 即原文 noteRef 的 note（本函 editorNotes 的序，0 起），轉成 noteRef（形狀同原文 ann）。"""
    clean, marks = parse_tr_marks(zh)
    ann = []
    for pos, n in marks:
        if not (0 <= n < len(notes)):
            raise ValueError(f'#{lid} 譯文 [註{n}] 超出本函編按範圍（0–{len(notes) - 1}）')
        ann.append(dict(type='noteRef', start=pos, end=pos, note=n))
    d = dict(zh=clean, by=TR_BY)
    if ann:
        d['ann'] = ann
    return d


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


# 全書通用的形近字改正（2026-12-08，逐處對頁圖與 Acrobat 文字層，語境無歧義者）：Vision 把干讀成千、呈讀成早、目讀成日、末讀成未。
# 這幾個詞在全書沒有正確的用法，故不限頁。限頁的單處改正照舊登 glyph-fixes.tsv
GLOBAL_FIXES = [(re.compile(a), b) for a, b in [
    (r'若千', '若干'), (r'謹早', '謹呈'), (r'科日', '科目'), (r'(?<!問)題日', '題目'), (r'(?<!頁)頁未(?=[、，])', '頁末'), (r'鏊理', '整理'), (r'把掘', '把握'), (r'間家', '闔家'), (r'弟傅—敬啟', '弟傅——敬啟'), (r'秘書兼代行', '祕書兼代行'),
]]


def apply_glyph_fixes(v, pdf, scope, t, stats):
    t = apply_glyph_fixes_page(v, pdf, scope, t, stats)
    for pat, rep in GLOBAL_FIXES:
        t, k = pat.subn(rep, t)
        stats['global_fixed'] += k
    return t


def apply_glyph_fixes_page(v, pdf, scope, t, stats):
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
    forced_ord = collections.defaultdict(set)   # 頁 → 已由 glyph-fixes 指定的頁序號，不再配給其他候選
    for p, t in body:
        if book_page_of(v, p) is None:
            stats['errata_lines_dropped'] += 1
            continue
        x0, x1 = G['geo'].get((p, t), (None, None))
        t = apply_glyph_fixes(v, p, 'body', m.fix(t).strip(), stats)
        if T.is_page_number(t, book_page_of(v, p)):   # 頁碼漏進正文（「-1868-」「- 186.」）
            stats['pageno_lines_dropped'] += 1
            continue
        t, k = T.strip_runhead(t)
        stats['runhead_removed'] += k
        t = t.strip()
        t2 = T.space_sig_date(t)
        if t2 != t:
            stats['sig_date_spaced'] += 1
            t = t2
        if re.fullmatch(r'[•·．.]+', t):   # 頁眉「•傅斯年遺札 •」拆成兩框時剩下的圓點（第 3 卷 PDF 761 橫排表頁）
            stats['runhead_removed'] += 1
            continue
        forced = []   # glyph-fixes.tsv 的正字串可帶 [編按N]（N 為本頁腳註頁序）：Vision 漏讀的註號，依頁圖補
        while True:
            mk = T.INLINE_NOTE.search(t)
            if not mk:
                break
            o2idx = dict(fn_by_page.get(p, []))
            if int(mk.group(1)) in o2idx:
                forced.append((mk.start(), o2idx[int(mk.group(1))]))
                forced_ord[p].add(int(mk.group(1)))
                stats['mark_forced_glyphfix'] += 1
            t = t[:mk.start()] + t[mk.end():]
        if t:
            lines.append([p, t, x0, x1, forced])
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
                cands += [(li, i, k, d) for i, k, d in T.find_en_candidates(l[1])]
                continue
            mine = {i for x, i in lone if x == li}
            cands += [(li, i, k, d) for i, k, d in T.find_candidates(l[1], True, mine)]
        bypage = collections.defaultdict(list)
        for c in cands:
            bypage[lines[c[0]][0]].append(c)
        remove = collections.defaultdict(dict)   # 行序 → {位置: 註序或 None}
        for p, cs in bypage.items():
            ords = [o for o, _ in fn_by_page.get(p, []) if o not in forced_ord[p]]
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
            # 已有的強制註號（[編按N]）依刪字後的位置平移
            shift = lambda a: a - sum(1 for i in rm if i < a)
            lines[li][1] = ''.join(out)
            lines[li][4] = sorted([(shift(a), b) for a, b in lines[li][4]] + marks)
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
            sep = ' ' if T.join_space(prev, t) else ''
            off = len(prev) + len(sep)
            if newpage:
                out[-1]['breaks'].append((off, book_page_of(v, p)))
            out[-1]['marks'] += [(off + a, b) for a, b in marks]
            out[-1]['t'] = prev + sep + t
        ended = x1 is None or x1 < G['right'].get(p, 1.0) - 0.04 or standalone
    for o in out:
        if T.is_english(o['t']):
            o['lang'] = 'en'
            t2, pos = T.normalize_en(o['t'], stats)
            if t2 != o['t']:
                stats['en_paras_normalized'] += 1
                o['t'] = t2
                o['breaks'] = [(pos[a], b) for a, b in o['breaks']]
                o['marks'] = [(pos[a], b) for a, b in o['marks']]
    for o in out:   # 跨行併段後才連成的詞（「若」行末、「千」次行首）；改字等長，位置不動
        if not o.get('lang'):
            for pat, rep in GLOBAL_FIXES:
                o['t'], k = pat.subn(rep, o['t'])
                stats['global_fixed'] += k
    zh = [o for o in out if not o.get('lang')]
    if zh:
        texts = T.convert_quotes([o['t'] for o in zh], stats)
        for o, t in zip(zh, texts):
            o['t'] = t
    return out, english


def verified_body(no, footnote_idx):
    """校訂稿：一行一段；〔頁N〕行記為下一段的換頁點；[編按N] 轉為本函第 N 條腳註的註號。
    〔頁N續〕表示原書該頁首行不低格、接續上一頁末段（2026-12-14 加：上一段剛好以句號收在頁末時，
    單看文字分不出是否另起一段，由對頁圖轉錄的人標明）。"""
    p = MAT / 'texts' / f'{no}.txt'
    if not p.exists():
        return None
    out, pending, cont = [], None, False
    for line in p.read_text(encoding='utf-8').splitlines():
        mm = re.match(r'^#?\s*〔頁(\d+)(續)?〕\s*$', line)
        if mm:
            pending = int(mm.group(1))
            cont = bool(mm.group(2))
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
        if pending and out and (cont or not re.search(r'[。」』）！？：]$', out[-1]['t'])):   # 換頁處段未完或標〔頁N續〕，接回上一段
            off = len(out[-1]['t'])
            out[-1]['breaks'].append((off, pending))
            out[-1]['marks'] += [(off + a, b) for a, b in marks]
            out[-1]['t'] += t
            pending, cont = None, False
            continue
        out.append({'t': t, 'breaks': [(0, pending)] if pending else [], 'marks': marks})
        pending, cont = None, False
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


EXCLUSIONS = FP.tsv(REPO / 'data/materials/register/ann-exclusions.tsv')
EXCLUSION_USED = set()
for _x in EXCLUSIONS:
    if _x['form'] not in _x['context']:
        sys.exit(f'ann-exclusions.tsv：#{_x["letter"]}「{_x["form"]}」不在 context 裡')


def find_persons(R, paras, letter_id, parties, dates):
    """逐段比對稱呼，判定所指。結果寫進各段 o['people'] = [(起, 迄, form, 判定)]，判定見 FP.resolve。"""
    hits = [(o, R.spans(o['t'], letter_id)) for o in paras]
    excl = [x for x in EXCLUSIONS if x['letter'] == str(letter_id).split('-')[0]]
    named = {e['pid'] for _, hs in hits for _, _, _, es in hs for e in es if e['type'] in ('本名', '異寫')}
    for o, hs in hits:
        out = []
        for a, b, form, es in hs:
            hit = next((x for x in excl if x['form'] == form and a >= x['context'].find(form) and
                        o['t'][a - x['context'].find(form):][:len(x['context'])] == x['context']), None)
            if hit:
                EXCLUSION_USED.add(id(hit))
                continue
            res = FP.resolve(o['t'], a, b, form, es, parties, dates, named)
            if res is not None:
                res['_types'] = sorted({e['type'] + ('（冠姓）' if e.get('derived') else '') for e in es})
                out.append((a, b, form, res))
        o['people'] = out


TOPIC_FIELDS = ['letter_id', 'topic_id', 'basis', 'judged_by']
REPLY_RE = re.compile(r'^([^\d（(「]{2,12}?)(\d{1,2}月\d{1,2}日)?(?:來書|手書|惠書|來電|來函|大函|手示|電|信|書|函)')


def subject_slugs():
    d = json.loads(SUBJECTS.read_text(encoding='utf-8'))
    return {x['slug'] for x in (d['subjects'] if isinstance(d, dict) else d)}


def letter_topics():
    if not TOPICS.exists():
        return []
    return FP.tsv(TOPICS)


def match_letter_ref(text, lid, index_by_id, R):
    """zhu-relations 的 reply_to／forwarded 文字（如「李濟4月7日惠書」）對到函目一函：寫明發信人與月日，
    且函目中該人致本函發信人、月日相同者恰一函，才成邊。回傳 (函號, 依據) 或 None。"""
    m = REPLY_RE.match(text.strip())
    if not m or not m.group(2):
        return None
    pid = R.person_of(m.group(1))
    if not pid:
        return None
    me = index_by_id[lid]
    my_senders = {x['id'] for x in me['people'] if 'sender' in x['roles']}
    md = m.group(2)
    hits = [e for e in index_by_id.values() if e['id'] != lid and e['date'] and e['date'].startswith(md)
            and any(x['id'] == pid and 'sender' in x['roles'] for x in e['people'])
            and any(x['id'] in my_senders and 'recipient' in x['roles'] for x in e['people'])
            and (not me['year'] or not e['year'] or int(me['year']) - 1 <= int(e['year']) <= int(me['year']))]
    if len(hits) != 1:
        return None
    return hits[0]['id'], f'本函所覆者寫作「{text.strip()}」；函目 #{hits[0]["id"]} 收發人與月日相合'


def build_network(index, letters, rel, zrel, attach_text):
    R = FP.Registry()
    by_id = {e['id']: e for e in index}
    edges = []
    persons, holdings = {}, {}
    for e in index:
        for x in e['people']:
            if x.get('ambiguous'):
                continue
            persons[x['id']] = x['name']
            for role in x['roles']:
                edges.append(dict(type=role, source=e['id'], target=x['id'],
                                  ground='函題' if role in ('sender', 'recipient') else '正文'))
        h = e['holding']
        if h['kind'] != 'none':
            hid = f'{h["kind"]}:{h["id"] or ""}'
            holdings[hid] = dict(id=hid, kind=h['kind'], institution=HOLDING_LABEL[h['kind']], holding=h['id'], oldId=h['oldId'])
            edges.append(dict(type='heldAt', source=e['id'], target=hid, ground='《遺札》題下來源註'))
    for r in letters:
        if r['seq'] != '0':
            edges.append(dict(type='encloses', source=r['no'], target=r['id'],
                              ground=f'函目附件標記「{r["marker"] or "附"}」'))
    for lid, z in zrel.items():
        if lid not in by_id:
            continue
        for col, ty in (('reply_to', 'replyTo'), ('forwarded', 'forwards')):
            for part in filter(None, re.split(r'[；;、]', z.get(col) or '')):
                hit = match_letter_ref(part, lid, by_id, R)
                if hit:
                    edges.append(dict(type=ty, source=lid, target=hit[0], ground=hit[1]))
    slugs = subject_slugs()
    topics = sorted({t['topic_id'] for t in letter_topics()})
    for t in letter_topics():
        edges.append(dict(type='topic', source=t['letter_id'], target=t['topic_id'], ground=t['basis']))
    return dict(schemaVersion=1, edgeTypes={k: list(v) for k, v in EDGE_TYPES.items()},
                nodes=dict(letter=[e['id'] for e in index],
                           person=[dict(id=k, name=v) for k, v in sorted(persons.items())],
                           holding=sorted(holdings.values(), key=lambda x: x['id']),
                           topic=[t for t in topics if t in slugs]),
                edges=edges)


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
        for a, b, form, res in o.get('people', []):
            x = dict(type='person', start=u16(t, a), end=u16(t, b), form=form)
            x.update({k: v for k, v in res.items() if not k.startswith('_')})
            ann.append(x)
        for a, b, ty, attrs in o.get('extra', []):
            ann.append(dict(type=ty, start=u16(t, a), end=u16(t, b), **attrs))
        ann.sort(key=lambda x: (x['start'], x['end']))
        d = {'t': t}
        if o.get('lang'):
            d['lang'] = o['lang']
        if o.get('layout'):
            d['layout'] = o['layout']
        if ann:
            d['ann'] = ann
        pub.append(d)
    return pub


def mark_extra(paras, telegram, date_printed, stats, log, lid):
    """standoff 補標記：supplied（編者補字【】）、dateCode（電報末單字日期，附 day）。只加標記，不改文字。"""
    cut = next((i for i, o in enumerate(paras) if o.get('attach')), len(paras))
    pm = re.search(r'(\d{1,2})月(\d{1,2})日', date_printed or '')
    for i, o in enumerate(paras):
        o['extra'] = []
        if o.get('lang'):
            continue
        for sm in T.RE_HAN_SPACE.finditer(o['t']):
            kind = T.classify_space(o['t'], sm.start())
            o['extra'].append((sm.start(), sm.end(), kind, {}))
            stats['space_' + kind] += 1
        for a, b, inner, role in T.find_supplied(o['t']):
            o['extra'].append((a, b, 'supplied', {'role': role} if role else {}))
            stats['supplied_' + (role or 'plain')] += 1
        if i == cut - 1:
            for a, b, ch, day in T.find_date_codes(o['t'], telegram):
                o['extra'].append((a, b, 'dateCode', {'day': day}))
                stats['date_code'] += 1
                ok = bool(pm) and int(pm.group(2)) == day
                stats['date_code_agree' if ok else 'date_code_disagree'] += 1
                log.append((lid, ch, day, date_printed, ok))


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
    R = FP.Registry()
    stats = collections.Counter()
    audit = []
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
            # 頁序號：註首若讀出數字註號且大於前一條，取該數字（腳註漏抽一條時，後面的註仍對得上正文的註號）；否則前一條加 1
            pk = (r['volume'], r['pdf_page'])
            mk = int(r['marker']) if re.fullmatch(r'\d{1,2}', r['marker'] or '') else 0
            page_ord[pk] = mk if mk > page_ord[pk] else page_ord[pk] + 1
            fn_rows[r['id']].append((int(r['pdf_page']), page_ord[pk], len(notes[r['id']])))
            d['n'] = len(fn_rows[r['id']])
        notes[r['id']].append(d)

    atts_of = collections.defaultdict(list)
    for r in letters:
        if r['seq'] != '0':
            atts_of[r['no']].append(r)

    TR, tr_errs = load_translations()
    if tr_errs:
        raise SystemExit('譯文層讀取失敗：' + '；'.join(tr_errs[:5]))
    index, shards, records = [], {1: {}, 2: {}, 3: {}}, []
    attach_tr = {}
    tr_used = set()
    sample = []
    attach_text = {}
    datecode_log = []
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
            _s = seg.get(int(r['no'])) if r['seq'] == '0' else None
            _title, _mp = T.display_title(entry['heading'], T.body_heading_name(_s['head']) if _s else None,
                                          split_names(rl.get('senders')) + split_names(rl.get('recipients')))
            if _title != entry['heading']:
                stats['heading_respaced'] += 1
            entry['heading'] = _title
            for _f in ('senders', 'recipients'):
                if entry[_f]:
                    for _k, _v in _mp.items():
                        entry[_f] = entry[_f].replace(_k, _v)
            if z:
                entry['zhu'] = dict(role=z['zhu_role'],
                                    replyTo=z['reply_to'] or None, forwarded=z['forwarded'] or None,
                                    encloses=z['encloses'] or None)
            # 發信人：發信人欄只有朱家驊一人者（主函與附件皆然）。多人署名照人工層記「共同署名」。
            _snd = split_names(rl.get('senders'))
            if _snd and all(R.person_of(n) == ZHU_PID for n in _snd):
                if entry['zhu'] is None:
                    entry['zhu'] = dict(role='發信人', replyTo=None, forwarded=None, encloses=None)
                elif '發信人' not in entry['zhu']['role'].split('、'):
                    entry['zhu']['role'] = '發信人、' + entry['zhu']['role']
                stats['zhu_sender'] += 1
            roles = collections.OrderedDict()
            amb_only = set()
            for f, role in (('senders', 'sender'), ('recipients', 'recipient')):
                for n in split_names(rl.get(f)):
                    pid = R.person_of(n)
                    if pid:
                        roles.setdefault(pid, [])
                        if role not in roles[pid]:
                            roles[pid].append(role)
            parties = set(roles)
            if r['seq'] == '0':
                for a in atts_of.get(r['no'], []):   # 附件的收發人也算本函正文的當事人
                    for f in ('senders', 'recipients'):
                        for n in split_names(rel.get(a['id'], {}).get(f)):
                            if R.person_of(n):
                                parties.add(R.person_of(n))
            iso, label = date_fields(r['year'], r['date_printed'])
            dates = FP.date_range(iso)
            paras, english, tr_text = [], False, ''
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
                if lid in LINES_LAYOUT:
                    for o in paras[LINES_LAYOUT[lid][0]:LINES_LAYOUT[lid][1] + 1]:
                        o['layout'] = 'lines'
                mark_extra(paras, '電' in (r['form'] or ''), r['date_printed'], stats, datecode_log, lid)
                # 人物
                find_persons(R, paras, r['no'], parties, dates)
                for o in paras:   # 英文人名併入前面的首字母縮寫與名（頭銜不併入）
                    prev_end, out = 0, []
                    for pa, pb, pform, pres in sorted(o.get('people', []), key=lambda x: x[0]):
                        if re.match(r'[A-Z]', o['t'][pa:pa + 1]):
                            na = T.extend_latin_name(o['t'], pa)
                            if prev_end <= na < pa:
                                stats['person_latin_extended'] += 1
                                pa, pform = na, o['t'][na:pb]
                        out.append((pa, pb, pform, pres))
                        prev_end = pb
                    o['people'] = out
                for pi, o in enumerate(paras):
                    for a, b, form, res in o['people']:
                        stats['person_spans'] += 1
                        if 'candidates' in res:
                            stats['person_unresolved_multi'] += 1
                        elif res.get('ambiguous'):
                            stats['person_ambiguous'] += 1
                        else:
                            stats['person_linked'] += 1
                        if 'id' in res and not res.get('ambiguous'):
                            roles.setdefault(res['id'], [])
                            if 'mentioned' not in roles[res['id']]:
                                roles[res['id']].append('mentioned')
                        elif 'id' in res:
                            amb_only.add(res['id'])
                        audit.append(dict(letter=lid, para=pi, form=form, types=res['_types'], id=res.get('id'),
                                          name=R.name.get(res.get('id'), ''), candidates=res.get('candidates'),
                                          ambiguous=bool(res.get('ambiguous')),
                                          context=o['t'][max(0, a - 12):b + 12]))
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
                    body = to_public(paras)
                    trs = {}
                    for pi, pb in enumerate(body):
                        if (lid, pi) in TR:
                            try:
                                pb['tr'] = trs[pi] = tr_object(lid, TR[(lid, pi)]['zh'], notes.get(lid, []))
                            except ValueError as e:
                                raise SystemExit(f'{e}（{TR[(lid, pi)]["file"]}，段 {pi}）')
                            tr_used.add((lid, pi))
                    for a, b in zip(cut, cut[1:]):
                        attach_tr[paras[a]['attach']] = '\n'.join(trs[i]['zh'] for i in range(a, b) if i in trs)
                    tr_text = '\n'.join(trs[i]['zh'] for i in range(cut[0]) if i in trs)
                    shards[v][lid] = dict(body=body, editorNotes=notes.get(lid, []),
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
                        for _, _, _, res in o.get('people', []):
                            if 'id' in res and not res.get('ambiguous'):
                                roles.setdefault(res['id'], [])
                                if 'mentioned' not in roles[res['id']]:
                                    roles[res['id']].append('mentioned')
                            elif 'id' in res:
                                amb_only.add(res['id'])
                    text = '\n'.join(o['t'] for o in sec)
                    tr_text = attach_tr.get(lid, '')
                else:
                    entry['incipit'] = entry['heading']
                    stats['attach_incipit_from_heading'] += 1
                    text = ''
                if notes.get(lid):
                    shards[v][lid] = dict(body=[], editorNotes=notes[lid], siteNotes=[])
            for pid in sorted(amb_only - set(roles)):
                roles[pid] = ['mentioned']
            entry['people'] = [dict(id=pid, name=R.name[pid], roles=rs,
                                    **({'ambiguous': True} if pid in amb_only and rs == ['mentioned'] else {}))
                               for pid, rs in roles.items()]
            stats[entry['status']] += 1
            if entry.get('incipit'):
                entry['incipit'] = T.cjk_latin_space(entry['incipit'])
            index.append(entry)
            mention_ids = [x['id'] for x in entry['people'] if 'mentioned' in x['roles'] and not x.get('ambiguous')]
            records.append(dict(
                id=f'fu-{lid}', letterId=lid, type='letter', sourceType='letter', collection='fu-sinian-yizha',
                review=entry['status'] if entry['status'] != 'attached' else 'draft',
                status=STATUS_LABEL[entry['status']],
                title=entry['heading'] + (f'（{entry["form"]}）' if entry['form'] else ''),
                dateIso=iso, dateLabel=label, volume=v, bookPages=str(entry['page']),
                senders=entry['senders'], recipients=entry['recipients'],
                zhu=entry['zhu']['role'] if entry['zhu'] else None,
                textIn=None if text or entry['seq'] == 0 else f'fu-{r["no"]}',
                text=text, translation=tr_text,
                parties=[x['id'] for x in entry['people'] if set(x['roles']) & {'sender', 'recipient'}],
                persons=mention_ids,
                notes='\n'.join(n['text'] for n in notes.get(lid, [])),
                holding=' '.join(x for x in (HOLDING_LABEL.get(entry['holding']['kind'], ''), entry['holding']['id'] or '',
                                             entry['holding']['oldId'] or '') if x),
            ))
    stale = sorted(set(TR) - tr_used)
    if stale:
        raise SystemExit(f'譯文 {len(stale)} 筆對不到原文段（函號／段序不在 v*.json）：{stale[:5]}')
    OUT.mkdir(parents=True, exist_ok=True)
    for e in index:   # 函目的 incipit 再統一補一次中西文間距（附件題等後設的 incipit 也涵蓋）
        if e.get('incipit'):
            e['incipit'] = T.cjk_latin_space(e['incipit'])
    doc = dict(source=SOURCE, status=STATUS, annTypes=sorted(ANN_TYPES), count=len(index), letters=index)
    (OUT / 'index.json').write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    for v, sh in shards.items():
        (OUT / f'v{v}.json').write_text(json.dumps(sh, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    used = sorted({p for x in records for p in x['parties'] + x['persons']})
    corpus = dict(schemaVersion=2, collection='fu-sinian-yizha', sourceType='letter',
                  note='《傅斯年遺札》函電全文檢索語料，一函（含附件）一筆。正文照原書字形，異體字折合在讀取端用 variants 做。'
                       '分層：title 函題、parties 收發人、persons 正文提及人物、body 正文（即 text 欄）、translation 本站譯文（translation 欄，原文為英文的段）、notes《遺札》編按、holding 典藏號；'
                       'parties、persons 為人物 id，其全部稱呼形式在頂層 persons。',
                  layers=SEARCH_LAYERS,
                  persons={pid: dict(name=R.name[pid], forms=R.forms_of[pid]) for pid in used},
                  variants=load_variants(),
                  stats=dict(records=len(records), chars=sum(len(x['text']) for x in records)),
                  records=records)
    (OUT / 'search.json').write_text(json.dumps(corpus, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    net = build_network(index, letters, rel, zrel, attach_text)
    (OUT / 'network.json').write_text(json.dumps(net, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    if os.environ.get('FU_PERSON_AUDIT'):
        Path(os.environ['FU_PERSON_AUDIT']).write_text(json.dumps(audit, ensure_ascii=False, indent=0), encoding='utf-8')
    lm = sum(1 for e in index if any('mentioned' in x['roles'] and not x.get('ambiguous') for x in e['people']))
    unused = [x for x in EXCLUSIONS if id(x) not in EXCLUSION_USED]
    if unused:
        sys.exit('ann-exclusions.tsv 有未排除任何一處者：' + '、'.join(f'#{x["letter"]}「{x["context"]}」' for x in unused))
    print(f'函目 {len(index)} 列；檢索 {len(records)} 筆、{corpus["stats"]["chars"]:,} 字；'
          f'人物比對 {stats["person_spans"]} 處（連結 {stats["person_linked"]}、ambiguous {stats["person_ambiguous"]}、'
          f'多人未判 {stats["person_unresolved_multi"]}），有 mentioned 的函 {lm}；關係網邊 '
          + '，'.join(f'{k} {v}' for k, v in sorted(collections.Counter(x['type'] for x in net['edges']).items())))
    for k in sorted(stats):
        print(f'  {k}: {stats[k]}')
    if os.environ.get('FU_SAMPLE_OUT'):
        Path(os.environ['FU_SAMPLE_OUT']).write_text(json.dumps(sample, ensure_ascii=False, indent=0), encoding='utf-8')
    check()


# ---------- 檢查 ----------
def utf16_slice(s, a, b):
    e = s.encode('utf-16-le')
    return e[2 * a:2 * b].decode('utf-16-le', errors='strict')


def check_tr(lid, i, tr, n_notes, errs):
    """段落的譯文物件 {zh, by, ann?}：ann 只准 noteRef，位置與 note 範圍同原文的規則。"""
    if not (isinstance(tr, dict) and set(tr) <= {'zh', 'by', 'ann'} and {'zh', 'by'} <= set(tr)):
        errs.append(f'#{lid} 段 {i} tr 欄位不符 {sorted(tr) if isinstance(tr, dict) else tr}')
        return
    zh = tr['zh']
    if not (isinstance(zh, str) and zh.strip()):
        errs.append(f'#{lid} 段 {i} tr.zh 為空')
        return
    if tr['by'] != TR_BY:
        errs.append(f'#{lid} 段 {i} tr.by 應為「{TR_BY}」')
    if '[註' in zh:
        errs.append(f'#{lid} 段 {i} tr.zh 殘留 [註 標記')
    L = u16len(zh)
    for a in tr.get('ann', []):
        s, e = a.get('start'), a.get('end')
        if not (a.get('type') == 'noteRef' and isinstance(s, int) and s == e and 0 <= s <= L
                and isinstance(a.get('note'), int) and 0 <= a['note'] < n_notes and set(a) == {'type', 'start', 'end', 'note'}):
            errs.append(f'#{lid} 段 {i} tr.ann 項不合（只准零寬 noteRef，位置在 0–{L}，note 在 0–{n_notes - 1}）：{a}')


def check_translations(bodies, TR, errs):
    """譯文表與產物對帳。回 (已譯段數, 缺譯的英文段數)。三項：src_sha1 對現行原文（不符報錯）、缺譯只計數、[註N] 與原文註號集合一致。"""
    seen, translated, missing = set(), 0, 0
    for lid, b in bodies.items():
        for i, para in enumerate(b['body']):
            row = TR.get((lid, i))
            if row is None:
                if para.get('lang') == 'en':
                    missing += 1
                if 'tr' in para:
                    errs.append(f'#{lid} 段 {i} 產物有 tr 而 translations 無此列')
                continue
            seen.add((lid, i))
            translated += 1
            where = f'{row["file"]} #{lid} 段 {i}'
            if row['src_sha1'] != sha10(para['t']):
                errs.append(f'{where} src_sha1 {row["src_sha1"]} 與現行原文 {sha10(para["t"])} 不符（原文改過，須重譯）')
            if not row['zh'].strip():
                errs.append(f'{where} zh 為空')
            clean, marks = parse_tr_marks(row['zh'])
            if '[註' in clean:
                errs.append(f'{where} 有無法解讀的 [註 標記')
            ns = b['editorNotes']
            want = {a['note'] for a in para.get('ann', []) if a['type'] == 'noteRef'}
            got = {n for _, n in marks}
            if want != got:
                errs.append(f'{where} 譯文註號 {sorted(got)} 與原文註號 {sorted(want)} 不一致')
            try:
                if para.get('tr') != tr_object(lid, row['zh'], ns):
                    errs.append(f'{where} 產物的 tr 與 translations 不一致（須重建）')
            except ValueError as e:
                errs.append(f'{where} {e}')
    for k, row in TR.items():
        if k not in seen:
            errs.append(f'{row["file"]} {k[0]}/{k[1]} 對不到原文段')
    return translated, missing


def check_para(lid, i, para, n_notes, people_ids, errs, pids_all=frozenset()):
    t = para.get('t')
    if not isinstance(t, str):
        errs.append(f'#{lid} 段 {i} 無 t')
        return
    if para.get('layout', 'lines') != 'lines':
        errs.append(f'#{lid} 段 {i} layout 只能為 lines')
    if set(para) - {'t', 'ann', 'lang', 'tr', 'layout'} or para.get('lang', 'en') != 'en':
        errs.append(f'#{lid} 段 {i} 有未登記欄位或 lang 值 {sorted(set(para) - {"t", "ann"})}')
    if 'tr' in para:
        check_tr(lid, i, para['tr'], n_notes, errs)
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
            if set(a) - {'type', 'start', 'end', 'form', 'id', 'candidates', 'ambiguous'}:
                errs.append(f'#{lid} 段 {i} person 有未登記屬性 {sorted(set(a))}')
            if re.match(r'[A-Z]', a.get('form', '')):
                pre = utf16_slice(t, 0, s)
                if T.extend_latin_name(pre, len(pre)) < len(pre):
                    errs.append(f'#{lid} 段 {i} person「{a.get("form")}」前緊接首字母縮寫或名而未納入區間：{pre[-12:]}')
            if utf16_slice(t, s, e) != a.get('form'):
                errs.append(f'#{lid} 段 {i} person 區間文字「{utf16_slice(t, s, e)}」≠ form「{a.get("form")}」')
            if 'id' in a:
                if 'candidates' in a:
                    errs.append(f'#{lid} 段 {i} person 同時有 id 與 candidates')
                if a['id'] not in pids_all:
                    errs.append(f'#{lid} 段 {i} person id {a["id"]} 不在人物權威檔')
                if a['id'] not in people_ids:
                    errs.append(f'#{lid} 段 {i} person {a["id"]} 不在函目 people')
            else:
                c = a.get('candidates')
                if not (isinstance(c, list) and len(c) >= 2 and all(x in pids_all for x in c) and a.get('ambiguous') is True):
                    errs.append(f'#{lid} 段 {i} person 無 id 時須有兩個以上候選且標 ambiguous：{a}')
            if 'ambiguous' in a and a['ambiguous'] is not True:
                errs.append(f'#{lid} 段 {i} person ambiguous 只能為 true')
        if ty == 'dateCode':
            ch = utf16_slice(t, s, e)
            if T.DAY_CODE.get(ch) != a.get('day') or set(a) - {'type', 'start', 'end', 'day'}:
                errs.append(f'#{lid} 段 {i} dateCode「{ch}」與 day {a.get("day")} 不符（韻目代日表 {T.DAY_CODE.get(ch)}）')
        if ty in ('honorificSpace', 'separator', 'spaceUnclassified', 'nameAlign'):
            if utf16_slice(t, s, e) != ' ' or set(a) - {'type', 'start', 'end'}:
                errs.append(f'#{lid} 段 {i} {ty} 區間不是單一半形空格')
        if ty == 'supplied':
            tx = utf16_slice(t, s, e)
            if not (tx.startswith('【') and tx.endswith('】')) or set(a) - {'type', 'start', 'end', 'role'} or a.get('role') not in (None, 'cable', 'label'):
                errs.append(f'#{lid} 段 {i} supplied 區間「{tx}」不是【…】或屬性不符')
        if ty == 'attachmentHeading' and not (s == 0 and e == L):
            errs.append(f'#{lid} 段 {i} attachmentHeading 應涵蓋全段')


def check(out_dir=None, quiet=False, tr_dir=None):
    out_dir = Path(out_dir) if out_dir else OUT
    errs = []
    idx_p = out_dir / 'index.json'
    paths = [idx_p] + [out_dir / f'v{v}.json' for v in (1, 2, 3)] + [out_dir / 'search.json', out_dir / 'network.json']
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
    PN = {p['id']: p['name'] for p in FP.tsv(FP.REG / 'persons.tsv')}
    pids_all = frozenset(PN)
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
    TR, tr_errs = load_translations(tr_dir)
    errs += tr_errs
    n_tr, n_miss = check_translations(bodies, TR, errs)
    apos = 0
    unbal = 0
    H = '一-鿿'
    note_start = T.note_start_re(load_holdings_module().NOTE_TERMS)
    en_n = en_fw = 0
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
                    and set(x) <= {'id', 'name', 'roles', 'ambiguous'}):
                errs.append(f'#{lid} people 項結構不符：{x}')
            elif x['id'] not in pids_all or x.get('name') != PN.get(x['id']):
                errs.append(f'#{lid} people {x["id"]} 不在人物權威檔或 name 不符')
            else:
                pids.add(x['id'])
        b = bodies.get(lid)
        if b:
            for i, para in enumerate(b['body']):
                check_para(lid, i, para, len(b['editorNotes']), pids, errs, pids_all)
                t = para.get('t', '')
                if e['status'] == 'draft' and note_start.match(t):
                    errs.append(f'#{lid} 段 {i} 以註號加編者用語開段（腳註混入正文）：{t[:30]}')
                if T.RE_PAGENO_PARA.fullmatch(t):
                    errs.append(f'#{lid} 段 {i} 整段是頁碼：{t}')
                if para.get('lang') == 'en':
                    en_n += 1
                    if not re.search(f'[{H}]', t) and any(ch in T.FW_PUNCT for ch in t):
                        errs.append(f'#{lid} 段 {i} 英文段（無漢字）含全形標點：{t[:40]}')
                    en_fw += len(T.RE_EN_FW_BETWEEN.findall(t))
                    for mm in T.RE_EN_QUOTE_GLUED.finditer(t):
                        errs.append(f'#{lid} 段 {i} 英文段引號緊貼字母：{t[max(0, mm.start() - 10):mm.end() + 10]}')
                    if T.RE_ORD_RESIDUE.search(t):
                        errs.append(f'#{lid} 段 {i} 英文段序數上標誤讀未改：{T.RE_ORD_RESIDUE.search(t).group(0)}')
            if e.get('lang') != 'en':
                txt = ''.join(p['t'] for p in b['body'] if p.get('lang') != 'en')
                apos += len(re.findall(rf"(?<=[{H}])'|'(?=[{H}])", txt))
                if not all(T.balanced([txt], a, z) for a, z in ('「」', '『』')):
                    unbal += 1
    # 2026-12-08：函題、收發信方的西文名黏連（ZelligHarris）與中文緊接拉丁字母（傅斯年致Zellig Harris）
    for e in doc['letters']:
        for f in ('heading', 'senders', 'recipients', 'incipit'):
            val = e.get(f) or ''
            if re.search(r'[a-z][A-Z][a-z]', val):
                errs.append(f'#{e["id"]} {f} 西文名小寫接大寫黏連（缺空格）：{val[:40]}')
            if T.RE_CJK_LAT.search(val):
                errs.append(f'#{e["id"]} {f} 中文緊接拉丁字母（中西文之間須一個半形空格）：{val[:40]}')
    # 2026-12-08：段尾殘留註號數字、「頁」辨讀錯、補字【】登記
    alltext_conf = '\n'.join(p['t'] for b in bodies.values() for p in b['body'] if p.get('lang') != 'en') + '\n' + '\n'.join(n['text'] for b in bodies.values() for n in b['editorNotes'])
    reg = {r['inner']: int(r['count']) for r in FP.tsv(SUPPLIED_REG)} if SUPPLIED_REG.exists() else {}
    got = collections.Counter()
    for lid, b in bodies.items():
        for i, para in enumerate(b['body']):
            t = para.get('t', '')
            if para.get('lang') == 'en' and lid not in EN_APOS_OK and RE_EN_APOS_NOTE.search(t):
                mm = RE_EN_APOS_NOTE.search(t)
                errs.append(f'#{lid} 段 {i} 英文段撇號緊貼字詞而其後不是字母（註號殘形，未接成 noteRef）：{t[max(0, mm.start() - 14):mm.end() + 6]}')
            if para.get('lang') != 'en' and lid not in GAP_COLON_OK and (mm := RE_GAP_COLON.search(t)):
                errs.append(f'#{lid} 段 {i} 漢字之間的冒號不在白名單語境（原書為空白，被讀成冒號；敬空須為半形空格）：{t[max(0, mm.start() - 8):mm.end() + 6]}')
            if para.get('lang') != 'en' and lid not in PUNCT_PAIR_OK and RE_PUNCT_PAIR.search(t):
                mm = RE_PUNCT_PAIR.search(t)
                errs.append(f'#{lid} 段 {i} 連續兩個標點（註號讀成標點，或敬空處多讀）：{t[max(0, mm.start() - 8):mm.end() + 4]}')
            if para.get('lang') != 'en' and len(t) <= 60 and T.RE_SIG_DATE.match(t):
                errs.append(f'#{lid} 段 {i} 署名緊接日期（排印本署名與日期同行而中間有空，須補一個半形空格）：{t[-24:]}')
            if para.get('lang') != 'en' and lid not in CIRC_SYM_OK and (mm := RE_CIRC_SYM.search(t)):
                errs.append(f'#{lid} 段 {i} 圈號或圈字母的辨讀殘形（@©◎®＠bD，原書為 ㊀㊁ 圈號與ⓐⓑ圈字母，應為 ①② 與 ⓐⓑ）：{t[max(0, mm.start() - 8):mm.end() + 8]}')
            if para.get('lang') != 'en' and lid not in CIRC_SYM_OK:
                for o, cs in CIRC_MISREAD.items():
                    for mm in re.finditer(RE_CIRC_POS + '[' + cs + '](?=[^內本前後夜下薪份底中初月時百十千萬午晚年日。，、；：！？)）」』\s])', t):
                        near = t[max(0, mm.start() - 120):mm.end() + 120]
                        if re.search('[' + '①②③④⑤⑥⑦⑧'[max(0, o - 2):o + 1] + ']', near) and (mm.start() == 0 or t[mm.start() - 1] in '：；，。）（、」…'):
                            errs.append(f'#{lid} 段 {i} 圈號被讀成漢字「{mm.group()}」（與鄰近圈號連號）：{t[max(0, mm.start() - 8):mm.end() + 10]}')
            if para.get('lang') != 'en' and lid not in SYM_OK and lid not in PUNCT_PAIR_OK and lid not in TAIL_DIGIT_OK:
                if (mm := RE_SYM3.search(t)):
                    errs.append(f'#{lid} 段 {i} 三個以上符號連用（註號或空白被讀成標點）：{t[max(0, mm.start() - 8):mm.end() + 6]}')
                if len(t.strip()) <= 2 and not re.search(r'[\w\u4e00-\u9fff]', t):
                    errs.append(f'#{lid} 段 {i} 整段只有符號：{t!r}')
                if RE_SALUTE_TAIL.search(t) or RE_SIG_TAIL.search(t):
                    errs.append(f'#{lid} 段 {i} 稱謂行末或署名日期之後殘留符號（註號殘形）：{t[-14:]}')
            if para.get('lang') != 'en' and RE_TAIL_DIGIT.search(t) and lid not in TAIL_DIGIT_OK:
                errs.append(f'#{lid} 段 {i} 段尾殘留註號數字（「標點＋數字」結尾，註號未接成 noteRef）：{t[-20:]}')
            for mm in re.finditer(r'【([^】]{1,12})】', t):
                got[mm.group(1)] += 1
        for n in b['editorNotes']:
            mm = RE_PAGE_MISREAD.search(n['text'])
            if mm:
                errs.append(f'#{lid} 編按「頁」辨讀錯（{mm.group(0)}）：{n["text"][:24]}')
        for i, para in enumerate(b['body']):
            mm = RE_PAGE_MISREAD.search(para.get('t', ''))
            if mm:
                errs.append(f'#{lid} 段 {i} 正文有「頁」辨讀錯（{mm.group(0)}）')
    for pat, why in CONFUSABLE_BAD:
        hits = re.findall(f'.{{0,6}}(?:{pat}).{{0,4}}', alltext_conf)
        if hits:
            errs.append(f'形近字辨讀錯 {len(hits)} 處（{why}）：{hits[0]}')
    sup_ann = sum(1 for b in bodies.values() for para in b['body'] for a in para.get('ann', []) if a.get('type') == 'supplied')
    if sup_ann != sum(got.values()):
        errs.append(f'正文【】共 {sum(got.values())} 處，supplied 標註 {sup_ann} 個，兩者不符')
    for x, n in got.items():
        if x not in reg:
            errs.append(f'補字【{x}】未登記於 supplied-registry.tsv（{n} 處）；新字須看頁圖確認為原書所印再登記')
        elif n > reg[x]:
            errs.append(f'補字【{x}】{n} 處，多於登記的 {reg[x]} 處')
    if sum(got.values()) < 50:
        errs.append(f'補字【】只有 {sum(got.values())} 處，少於下限 50（檢查等於沒做）')
    if en_n < LIMITS['en_paras_min']:
        errs.append(f'英文段只有 {en_n} 段，少於下限 {LIMITS["en_paras_min"]}（lang 標記或段落切分壞了，英文段的檢查等於沒做）')
    if en_fw > LIMITS['en_fw_between_latin']:
        errs.append(f'英文段內兩側皆拉丁字母的全形標點 {en_fw} 處，超過上限 {LIMITS["en_fw_between_latin"]}')
    if apos > LIMITS['apos_cjk']:
        errs.append(f'漢字旁殘留半形「\'」{apos} 處，超過上限 {LIMITS["apos_cjk"]}')
    if unbal > LIMITS['quote_unbalanced_letters']:
        errs.append(f'引號不成對的函 {unbal}，超過上限 {LIMITS["quote_unbalanced_letters"]}')
    alltext = '\n'.join(p['t'] for b in bodies.values() for p in b['body']) + '\n'.join(
        n['text'] for b in bodies.values() for n in b['editorNotes'])
    alltext_gf = alltext.replace('做所長', '').replace('做院長', '').replace('做校長', '')   # 這三詞原書即作做，不算誤字串殘留
    for r in GLYPH_FIXES:
        # 只補註號的列（錯字串包含於去註號後的正字串，如「立立點發」→「立立點[編按3]發」）不查錯字串殘留，只查正字串在
        right = T.INLINE_NOTE.sub('', r['right'])   # 正字串可帶 [編按N]（補註號），比對時去掉；英文行另比對英文段正規化後的寫法
        if (len(r['wrong']) > 1 and r['wrong'] in alltext_gf and r['wrong'] not in right) or not (right in alltext or T.normalize_en(right)[0] in alltext):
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
            'dateLabel', 'volume', 'bookPages', 'senders', 'recipients', 'zhu', 'textIn', 'text',
            'parties', 'persons', 'notes', 'holding', 'translation'}
    if corpus.get('layers') != SEARCH_LAYERS:
        errs.append(f'search.json layers 應為 {SEARCH_LAYERS}')
    sp_persons = corpus.get('persons') or {}
    for pid, v in sp_persons.items():
        if pid not in pids_all or v.get('name') != PN[pid] or not v.get('forms') or PN[pid] not in v['forms']:
            errs.append(f'search.json persons {pid} 不在人物權威檔、name 不符或 forms 未含本名')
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
        for k in ('parties', 'persons'):
            if not isinstance(r[k], list) or any(p not in sp_persons for p in r[k]):
                errs.append(f'{r["id"]} {k} 有不在頂層 persons 的 id')
        for k in ('notes', 'holding', 'title', 'translation'):
            if not isinstance(r[k], str):
                errs.append(f'{r["id"]} {k} 應為字串')
    # 譯文檢索層：各筆 translation 的各行，合起來等於全部 tr.zh 的各行
    want_lines = collections.Counter(x for b in bodies.values() for p in b['body'] if 'tr' in p for x in p['tr']['zh'].split('\n'))
    got_lines = collections.Counter(x for r in recs if isinstance(r.get('translation'), str) and r['translation']
                                    for x in r['translation'].split('\n'))
    if want_lines != got_lines:
        errs.append(f'search.json 的 translation 層與段落 tr 不符（缺 {sum((want_lines - got_lines).values())} 行，多 {sum((got_lines - want_lines).values())} 行）')
    pe = {e['id']: e for e in doc['letters']}
    for r in recs:
        e = pe.get(r['letterId'])
        if e is None:
            continue
        want_p = [x['id'] for x in e['people'] if set(x['roles']) & {'sender', 'recipient'}]
        want_m = [x['id'] for x in e['people'] if 'mentioned' in x['roles'] and not x.get('ambiguous')]
        if r['parties'] != want_p or r['persons'] != want_m:
            errs.append(f'{r["id"]} parties／persons 與函目 people 不符')
    # 函電關係網
    errs += check_network(out_dir / 'network.json', set(ids), pids_all)
    errs += check_topics(set(ids))
    return report(errs, quiet, apos=apos, unbal=unbal, n_tr=n_tr, n_miss=n_miss)


def check_network(p, letter_ids, pids_all):
    errs = []
    net = json.loads(p.read_text(encoding='utf-8'))
    if net.get('edgeTypes') != {k: list(v) for k, v in EDGE_TYPES.items()}:
        errs.append('network.json edgeTypes 與 EDGE_TYPES 不符')
    nodes = net.get('nodes', {})
    if set(nodes) != {'letter', 'person', 'holding', 'topic'}:
        errs.append(f'network.json 節點種類不符：{sorted(nodes)}')
        return errs
    have = {'letter': set(nodes['letter']), 'person': {x['id'] for x in nodes['person']},
            'holding': {x['id'] for x in nodes['holding']}, 'topic': set(nodes['topic'])}
    if have['letter'] != letter_ids:
        errs.append('network.json 函節點與函目不一致')
    if not have['person'] <= pids_all:
        errs.append('network.json 有不在人物權威檔的人物節點')
    for k, x in enumerate(net.get('edges', [])):
        ty = x.get('type')
        if ty not in EDGE_TYPES:
            errs.append(f'network.json 邊 {k} 型別 {ty} 不在封閉集合')
            continue
        a, b = EDGE_TYPES[ty]
        if x.get('source') not in have[a] or x.get('target') not in have[b]:
            errs.append(f'network.json 邊 {k}（{ty}）端點不存在：{x.get("source")} → {x.get("target")}')
        if not (isinstance(x.get('ground'), str) and x['ground'].strip()):
            errs.append(f'network.json 邊 {k}（{ty}）無依據')
        if set(x) != {'type', 'source', 'target', 'ground'}:
            errs.append(f'network.json 邊 {k} 欄位不符')
    return errs


def check_topics(letter_ids):
    errs = []
    if not TOPICS.exists():
        return ['缺 letter-topics.tsv']
    head = next(l for l in open(TOPICS, encoding='utf-8') if not l.startswith('#')).rstrip('\n').split('\t')
    if head != TOPIC_FIELDS:
        errs.append(f'letter-topics.tsv 欄位應為 {TOPIC_FIELDS}')
    slugs = subject_slugs()
    for r in letter_topics():
        if r['letter_id'] not in letter_ids or r['topic_id'] not in slugs or not r['basis'] or not r['judged_by']:
            errs.append(f'letter-topics.tsv 列不合：{r}')
    return errs


def report(errs, quiet, **info):
    if quiet:
        return errs
    for e in errs[:30]:
        print('✗', e)
    if errs:
        print(f'build-fu-yizha-public --check：{len(errs)} 項錯')
        sys.exit(1)
    print(f'build-fu-yizha-public --check：通過（漢字旁殘留「\'」{info.get("apos")}、引號不成對的函 {info.get("unbal")}；譯文 {info.get("n_tr")} 段，英文段尚缺譯 {info.get("n_miss")} 段）')
    return errs


if __name__ == '__main__':
    if '--check' in sys.argv:
        extra = [a for a in sys.argv[1:] if a != '--check']
        check(extra[0] if extra else None)
    else:
        build()
