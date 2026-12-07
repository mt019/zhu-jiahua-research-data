#!/usr/bin/python3
"""fu_yizha_text.py、fu_yizha_persons.py 的單元測試；build-fu-yizha-public.py、build-persons.py、build-fu-yizha-backmatter.py
三支 --check 的反向測試（竄改產物副本，檢查須報錯）。接 validate。"""
import copy, importlib.util, json, re, shutil, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import fu_yizha_text as T  # noqa: E402
import fu_yizha_persons as FP  # noqa: E402

spec = importlib.util.spec_from_file_location('pub', HERE / 'build-fu-yizha-public.py')
pub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pub)


def load(name, file):
    sp = importlib.util.spec_from_file_location(name, HERE / file)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


bp = load('bp', 'build-persons.py')
bm = load('bm', 'build-fu-yizha-backmatter.py')

fails = []


N_UNIT = 0
N_REV = 0


def eq(name, got, want):
    global N_UNIT
    N_UNIT += 1
    if got != want:
        fails.append(f'{name}：得 {got!r}，應為 {want!r}')


# ---------- 單元 ----------
eq('註號候選：漢字旁撇號', [c[1] for c in T.find_candidates("往見袁次長'，請其保釋")], ['sym'])
eq('註號候選：英文撇號不算', T.find_candidates("Communist's business"), [])
eq('註號候選：句末數字', [(c[1], c[2]) for c in T.find_candidates('恐月內不能飛漢。年。3')], [('digit', 3)])
eq('註號候選：年份不算', T.find_candidates('，1946年10月3日，4版。'), [])
eq('註號候選：行末開引號', [c[1] for c in T.find_candidates('弟斯年 七、五「')], ['lbr'])
eq('註號候選：「*號」不算', T.find_candidates('以上有*號者'), [])
eq('配對：數字依值', T.match_page([(0, 'digit', 2), (5, 'sym', None)], [1, 2]), ({0: 2, 1: 1}, {0, 1}))
eq('配對：數目不等，撇號刪、星號留', T.match_page([(0, 'sym', None), (3, 'star', None)], [1]), ({}, {0}))
eq('不成對彎引號', T.lone_quotes(['前日忘記給許祕書長”寫信']), {(0, 9)})
eq('成對彎引號不算', T.lone_quotes(['說，“不可懷也”。']), set())
st = __import__('collections').Counter()
eq('句點：空抬', T.clean_dots('希即轉呈. 蔡院長', st), '希即轉呈 蔡院長')
eq('句點：署名與日期', T.clean_dots('學生斯年謹呈.九月十一日', st), '學生斯年謹呈 九月十一日')
eq('句點：雜訊', T.clean_dots('方可充分.！工作', st), '方可充分！工作')
eq('句點：英文句末保留', T.clean_dots('外國通信員.At that', st), '外國通信員.At that')
eq('句點：列點保留', T.clean_dots('一.做所無權', st), '一.做所無權')
eq('引號轉換', T.convert_quotes(['說，“不可懷也”。'], st), ['說，「不可懷也」。'])
eq('撇號不轉', T.convert_quotes(["Cassier’s 書"], st), ["Cassier’s 書"])
eq('incipit 去稱謂', T.incipit(['濟之、彥堂兩兄：寅恪昨來大談，其言頗有可采。']), '寅恪昨來大談，其言頗有可采。')
eq('incipit 斷在標點', T.incipit(['某兄：' + '甲' * 20 + '，' + '乙' * 30]), '甲' * 20 + '⋯⋯')
eq('人名最長優先', T.find_people('李濟之與李濟', ['李濟之', '李濟']), [[0, 3, '李濟之'], [4, 6, '李濟']])
eq('UTF-16 位置', pub.u16('𠀀甲', 1), 2)

# 2026-12-07：註號殘形、英文段標點、腳註區判準
eq('註號候選：冒號後接漢字的數字', [(c[1], c[2]) for c in T.find_candidates('彥堂我兄：2連接兩書')], [('digit', 2)])
eq('註號候選：右括號後接逗號的數字', [(c[1], c[2]) for c in T.find_candidates('得一骨場（？）3，此實')], [('digit', 3)])
eq('註號候選：冒號後數字接逗號不算', T.find_candidates('檔號：3，'), [])
eq('英文行註號殘形', [c[1] for c in T.find_en_candidates("To Professor Paul Pettiot' ，")], ['esym'])
eq('英文行複數所有格不算', T.find_en_candidates("the scholars' work"), [])
en = lambda t: T.normalize_en(t)[0]
eq('英文段：全形括號與逗號', en('seasons （October to March） contributed，perhaps'), 'seasons (October to March) contributed, perhaps')
eq('英文段：空括號留一空', en('a short interval（ ）. Then'), 'a short interval ( ). Then')
eq('英文段：序數上標誤讀', en('before the 16" century.'), 'before the 16th century.')
eq('英文段：數字間逗號不加空', en('1，208 and 3。5'), '1,208 and 3.5')
eq('英文段：中文片段照留', en('附：傅斯年致Carl Whiting Bishop（稿）'), '附：傅斯年致Carl Whiting Bishop（稿）')
eq('英文段：夾在英文句中的漢字詞', en('Hainan 海南島，already a'), 'Hainan 海南島, already a')
eq('英文段：引號補空', en('he“dissolved”the Comintern'), 'he “dissolved” the Comintern')
eq('英文段：I am', en('Iam，'), 'I am,')
eq('英文段：位置對照', T.normalize_en('a（b）')[1], [0, 2, 3, 4, 5])
eq('跨行補空：& 起首', T.join_space('Mao Tse-tung', '& Co, but'), True)
eq('跨行補空：斷詞連字號', T.join_space('Mao Tse-', 'tung'), False)
eq('跨行補空：中文不補', T.join_space('弟斯年', '敬上'), False)
eq('頁碼行', (T.is_page_number('-1868-', 1868), T.is_page_number('- 186.', 1868), T.is_page_number('2060', 1868)), (True, True, False))
hm = load('hm', 'build-fu-yizha-holdings.py')
ns = T.note_start_re(hm.NOTE_TERMS)
eq('正文不得以註號加編者用語開段', [bool(ns.match(x)) for x in ('3 原稿此處空四格。', '5行首自註：「五千」', '原稿此處空一格。', '3月5日原稿寄出', '原稿即由吾兄逕寄')],
   [True, True, True, False, False])
eq('頁碼誤讀行', [hm.is_pageno_noise([dict(x0=x, y0=y, x1=x + 0.1, y1=y + 0.02, t=t)]) for x, y, t in
                  ((0.493, 0.949, '~20-'), (0.004, 0.930, '沙'), (0.16, 0.904, '1939）。'), (0.44, 0.80, '-806='))],
   [True, True, False, False])

# 漢字間空格分類
eq('敬空', T.classify_space('乞 兄一作', 1), 'honorificSpace')
eq('署名與日期', T.classify_space('弟斯年上 三月十一日', 4), 'separator')
eq('署名與日期（敬復）', T.classify_space('弟傅斯年敬復 六月三日', 6), 'separator')
eq('條列序號', T.classify_space('十四 徐昶先生（特約）', 2), 'separator')
eq('判不出', T.classify_space('語言 此事較明析', 2), 'spaceUnclassified')

# 英文人名範圍
for s_, nm, want in [('Professor L.C. Goodrich', 'Goodrich', 'L.C. Goodrich'), ('Dear Mr.C. W. Bishop', 'Bishop', 'C. W. Bishop'), ('Carl W. Bishop', 'Bishop', 'Carl W. Bishop'),
                     ('To Dr. Chen', 'Chen', 'Chen'), ('Thank Hu Shih', 'Shih', 'Shih')]:
    a_ = s_.index(nm)
    eq('英文人名範圍 ' + s_, s_[T.extend_latin_name(s_, a_):a_ + len(nm)], want)

# 函題西文名與中西文間距（2026-12-08）
eq('補中西文空格', T.cjk_latin_space('傅斯年致Zellig Harris（打字件）'), '傅斯年致 Zellig Harris（打字件）')
eq('日期不動', T.cjk_latin_space('（1930年10月6日）'), '（1930年10月6日）')
eq('名字黏連對函題行', T.display_title('傅斯年致ZelligHarris', '傅斯年致Zellig Harris', ['ZelligHarris']), ('傅斯年致 Zellig Harris', {'ZelligHarris': 'Zellig Harris'}))
eq('附件後備規則', T.display_title('DavidsonBlack致蔡元培', None, ['DavidsonBlack'])[0], 'Davidson Black 致蔡元培')

# 署名與日期（2026-12-08）
eq('署名補空格', T.space_sig_date('弟傅斯年敬上四月廿六日'), '弟傅斯年敬上 四月廿六日')
eq('署名已有空格不動', T.space_sig_date('弟傅斯年敬上 四月廿六日'), '弟傅斯年敬上 四月廿六日')
eq('帶問號', T.space_sig_date('傅斯年謹上十二月十九日？'), '傅斯年謹上 十二月十九日？')
eq('署名與日期間的冒號改空格', T.space_sig_date('弟斯年：一月卅日'), '弟斯年 一月卅日')
eq('正文句不動', T.space_sig_date('意彼能去北平之新環境中住上一年，亦有好處。'), '意彼能去北平之新環境中住上一年，亦有好處。')
eq('署名行日期行併段', T.join_space('學生斯年謹上', '十二月十九日'), True)

# 人物比對（小型權威檔）
_P = [dict(id='P1', name='李濟', kind='中文'), dict(id='P2', name='朱森', kind='中文'), dict(id='P3', name='裘善元', kind='中文'),
      dict(id='P4', name='孔祥熙', kind='中文'), dict(id='P5', name='黃炎培', kind='中文')]
_N = [dict(person_id='P1', form='李濟', type='本名', **{'from': '', 'to': ''}, scope='', source='s', ambiguous='', note=''),
      dict(person_id='P1', form='濟之', type='稱號', **{'from': '', 'to': ''}, scope='', source='s', ambiguous='homograph:17', note=''),
      dict(person_id='P2', form='子元', type='稱號', **{'from': '', 'to': ''}, scope='', source='s', ambiguous='multi:P3', note=''),
      dict(person_id='P3', form='子元', type='稱號', **{'from': '', 'to': ''}, scope='', source='s', ambiguous='multi:P2', note=''),
      dict(person_id='P3', form='裘善元', type='本名', **{'from': '', 'to': ''}, scope='', source='s', ambiguous='', note=''),
      dict(person_id='P4', form='孔院長', type='職務稱謂', **{'from': '1938-01-01', 'to': '1939-11-25'}, scope='', source='s', ambiguous='', note=''),
      dict(person_id='P5', form='任之', type='稱號', **{'from': '', 'to': ''}, scope='', source='s', ambiguous='homograph:13', note='')]
_R = FP.Registry(_P, _N)


def _res(text, parties=(), iso='1938-05', letter=None):
    hs = _R.spans(text, letter)
    named = {e['pid'] for _, _, _, es in hs for e in es if e['type'] == '本名'}
    return [(f, {k: v for k, v in (FP.resolve(text, a, b, f, es, set(parties), FP.date_range(iso), named) or {'none': 1}).items()})
            for a, b, f, es in hs]


eq('冠姓形最長優先', [f for f, _ in _res('李濟之來')], ['李濟之'])
eq('常用詞同形：前接漢字不連結', _res('救濟之款')[0][1], {'id': 'P1', 'ambiguous': True})
eq('常用詞同形：句首連結', _res('。濟之來信')[0][1], {'id': 'P1'})
eq('常用詞同形：後接敬稱連結', _res('與濟之兄談')[0][1], {'id': 'P1'})
eq('同形多人：收發人勝', _res('子元來', parties={'P3'})[0][1], {'id': 'P3'})
eq('同形多人：本函另見本名者勝', _res('裘善元；子元來')[1][1], {'id': 'P3'})
eq('同形多人：判不了', _res('子元來')[0][1], {'candidates': ['P2', 'P3'], 'ambiguous': True})
eq('職務稱謂在任期內', _res('孔院長', iso='1938-05')[0][1], {'id': 'P4'})
eq('職務稱謂不在任期內不標', _res('孔院長', iso='1941-05-01')[0][1], {'none': 1})
eq('職務稱謂只知年份跨期間端點', _res('孔院長', iso='1939')[0][1], {'id': 'P4', 'ambiguous': True})
eq('外文名比對鍵', bp.latin_key('Hughes, Ernest Richard'), bp.latin_key('Ernest Richard Hughes'))
eq('頁眉殘片', T.strip_runhead('•傅斯年遺札•附：捐款分配試算表')[0], '附：捐款分配試算表')

# 譯文層（2026-12-07）：[註N] 轉 noteRef、src_sha1、tr 物件
eq('譯文註號：位置在去標記後的字串上', pub.parse_tr_marks('傅斯年[註0]'), ('傅斯年', [(3, 0)]))
eq('譯文註號：句中與多個', pub.parse_tr_marks('甲[註2]乙[註10]丙'), ('甲乙丙', [(1, 2), (2, 10)]))
eq('譯文註號：UTF-16 位置', pub.parse_tr_marks('𠀀甲[註1]'), ('𠀀甲', [(3, 1)]))
eq('譯文註號：無註號', pub.parse_tr_marks('不能准予使用未刊材料'), ('不能准予使用未刊材料', []))
eq('src_sha1 為 UTF-8 sha1 前 10 碼', pub.sha10('Fussunien'), 'fea97e2d78')
_NOTES = [dict(kind='source', marker='', page=1, text='取自'), dict(kind='footnote', marker='', page=1, text='自註', n=1)]
eq('tr 物件：註號 N 即 noteRef 的 note', pub.tr_object('1', '傅斯年[註1]', _NOTES),
   dict(zh='傅斯年', by='本站譯', ann=[dict(type='noteRef', start=3, end=3, note=1)]))
eq('tr 物件：無註號不帶 ann', pub.tr_object('1', '同意', _NOTES), dict(zh='同意', by='本站譯'))
try:
    pub.tr_object('1', '同意[註2]', _NOTES)
    eq('tr 物件：註號超出本函編按', 'no error', 'ValueError')
except ValueError:
    eq('tr 物件：註號超出本函編按', 'ValueError', 'ValueError')
with tempfile.TemporaryDirectory() as _d:
    (Path(_d) / 'v9.tsv').write_text('letter\tidx\tsrc_sha1\tzh\tnote\n1\t0\tabc\t一\\n二\t\n1\t0\tabc\t重\t\n', encoding='utf-8')
    _rows, _errs = pub.load_translations(_d)
    eq('讀譯文表：\\n 還原、重複列報錯', (_rows[('1', 0)]['zh'], len(_errs)), ('一\n二', 1))
    (Path(_d) / 'v8.tsv').write_text('letter\tidx\tzh\n', encoding='utf-8')
    eq('讀譯文表：欄位不符報錯', len(pub.load_translations(_d)[1]), 2)
eq('讀譯文表：目錄不存在跳過', pub.load_translations('/nonexistent-dir'), ({}, []))

# ---------- 反向 ----------
base = pub.OUT


def run_tampered(name, fn):
    global N_REV
    N_REV += 1
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for f in base.glob('*.json'):
            shutil.copy(f, d / f.name)
        docs = {f.name: json.loads((d / f.name).read_text(encoding='utf-8')) for f in d.glob('*.json')}
        fn(docs)
        for k, v in docs.items():
            (d / k).write_text(json.dumps(v, ensure_ascii=False), encoding='utf-8')
        errs = pub.check(d, quiet=True)
        if not errs:
            fails.append(f'反向測試「{name}」：竄改後 --check 仍通過')


def run_tampered_tr(name, fn, expect_ok=False):
    """譯文層的反向測試：竄改產物與 translations/ 的副本，fn(docs, tr_dir)。expect_ok 為真時竄改後須通過（缺譯只計數）。"""
    global N_REV
    N_REV += 1
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for f in base.glob('*.json'):
            shutil.copy(f, d / f.name)
        td = d / 'tr'
        td.mkdir()
        for f in pub.TRANS.glob('v[0-9]*.tsv'):
            shutil.copy(f, td / f.name)
        docs = {f.name: json.loads(f.read_text(encoding='utf-8')) for f in d.glob('*.json')}
        fn(docs, td)
        for k, v in docs.items():
            (d / k).write_text(json.dumps(v, ensure_ascii=False), encoding='utf-8')
        errs = pub.check(d, quiet=True, tr_dir=td)
        if expect_ok and errs:
            fails.append(f'反向測試「{name}」：應通過卻報錯 {errs[:2]}')
        if not expect_ok and not errs:
            fails.append(f'反向測試「{name}」：竄改後 --check 仍通過')


def tr_rows(td):
    p = next(td.glob('v[0-9]*.tsv'))
    return p, p.read_text(encoding='utf-8').split('\n')


def tr_edit(td, letter, idx, col, fn):
    p = next(q for q in td.glob('v[0-9]*.tsv') if any(l.startswith(f'{letter}\t{idx}\t') for l in q.read_text(encoding='utf-8').split('\n')))
    out = []
    for l in p.read_text(encoding='utf-8').split('\n'):
        c = l.split('\t')
        if l.startswith(f'{letter}\t{idx}\t'):
            c[col] = fn(c[col])
        out.append('\t'.join(c))
    p.write_text('\n'.join(out), encoding='utf-8')


def first_tr(docs, need_ann=False):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for lid, b in docs[v].items():
            for i, p in enumerate(b['body']):
                if 'tr' in p and (not need_ann or 'ann' in p['tr']):
                    return lid, i, p
    raise SystemExit('產物中找不到帶 tr 的段落')


def first_body(docs, need=None):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for lid, b in docs[v].items():
            for p in b['body']:
                if need is None or any(a['type'] == need for a in p.get('ann', [])):
                    return lid, b, p
    raise SystemExit(f'產物中找不到帶 {need} 的段落')


def t_incipit(docs):
    next(e for e in docs['index.json']['letters'] if e['status'] == 'draft')['incipit'] = None


def t_apos(docs):
    _, _, p = first_body(docs)
    p['t'] += "甲'" * 30


def t_quotes(docs):
    n = 0
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            if b['body'] and n < 120:
                b['body'][0]['t'] += '「'
                n += 1


def t_person(docs):
    _, _, p = first_body(docs, 'person')
    a = next(a for a in p['ann'] if a['type'] == 'person')
    a['start'] += 1


def t_type(docs):
    _, _, p = first_body(docs, 'pageBreak')
    p['ann'].append(dict(type='indent', start=0, end=0))


def t_noteref(docs):
    _, _, p = first_body(docs, 'noteRef')
    next(a for a in p['ann'] if a['type'] == 'noteRef')['note'] = 999


def tt_orig_changed(docs, td):
    _, _, p = first_tr(docs)
    p['t'] += 'x'


def tt_sha_bad(docs, td):
    lid, i, _ = first_tr(docs)
    tr_edit(td, lid, i, 2, lambda x: '0' * 10)


def tt_note_dropped(docs, td):
    lid, i, p = first_tr(docs, True)
    tr_edit(td, lid, i, 3, lambda x: re.sub(r'\[註\d+\]', '', x))


def tt_note_extra(docs, td):
    lid, i, _ = first_tr(docs)
    tr_edit(td, lid, i, 3, lambda x: x + '[註9]')


def tt_tr_diverged(docs, td):
    _, _, p = first_tr(docs)
    p['tr']['zh'] += '甲'


def tt_tr_note_range(docs, td):
    _, _, p = first_tr(docs, True)
    p['tr']['ann'][0]['note'] = 999


def tt_tr_by(docs, td):
    _, _, p = first_tr(docs)
    p['tr']['by'] = 'AI'


def tt_search_layer(docs, td):
    next(r for r in docs['search.json']['records'] if r['translation'])['translation'] = ''


def tt_row_dangling(docs, td):
    p, rows = tr_rows(td)
    rows.insert(1, '450\t99\t0000000000\t多出的一列\t')
    p.write_text('\n'.join(rows), encoding='utf-8')


def tt_header(docs, td):
    p, rows = tr_rows(td)
    rows[0] = 'letter\tidx\tsha\tzh\tnote'
    p.write_text('\n'.join(rows), encoding='utf-8')


def tt_missing_ok(docs, td):
    # 缺譯只計數：同時自譯文表、產物段落與檢索層拿掉一段的譯文，--check 仍通過
    lid, i, p = first_tr(docs)
    line = p['tr']['zh']
    del p['tr']
    pth, rows = tr_rows(td)
    pth.write_text('\n'.join(l for l in rows if not l.startswith(f'{lid}\t{i}\t')), encoding='utf-8')
    r = next(r for r in docs['search.json']['records'] if line in r['translation'].split('\n'))
    ls = r['translation'].split('\n')
    ls.remove(line)
    r['translation'] = '\n'.join(ls)


def t_search(docs):
    docs['search.json']['records'].pop()


def t_breaks(docs):
    _, _, p = first_body(docs)
    p['breaks'] = [[0, 1]]


def t_roles(docs):
    e = next(e for e in docs['index.json']['letters'] if e['people'])
    e['people'][0]['roles'] = ['author']


def t_person_unknown(docs):
    _, _, p = first_body(docs, 'person')
    a = next(a for a in p['ann'] if a['type'] == 'person' and 'id' in a)
    a['id'] = 'P9999'


def t_person_cand(docs):
    _, _, p = first_body(docs, 'person')
    a = next(a for a in p['ann'] if a['type'] == 'person' and 'id' in a)
    del a['id']
    a['candidates'] = ['P0001']


def t_search_layer(docs):
    del docs['search.json']['records'][0]['holding']


def t_search_party(docs):
    r = next(r for r in docs['search.json']['records'] if r['parties'])
    r['parties'] = r['parties'][:-1]


def t_net_type(docs):
    docs['network.json']['edges'][0]['type'] = 'cites'


def t_net_dangling(docs):
    e = next(x for x in docs['network.json']['edges'] if x['type'] == 'encloses')
    e['target'] = '9999-1'


def t_net_ground(docs):
    docs['network.json']['edges'][0]['ground'] = ''


def t_glyph(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            for n in b['editorNotes']:
                n['text'] = n['text'].replace('朱逷先', '朱邊先')


def t_note_para(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '3 原稿此處空四格。'})


def t_note_para2(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '5行首自註：「五千實無幾何。」'})


def t_pageno_para(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '-1868-'})


def _first_en(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for lid, b in docs[v].items():
            for p in b['body']:
                if p.get('lang') == 'en' and not re.search('[一-鿿]', p['t']) and len(p['t']) > 40:
                    return p
    raise SystemExit('產物中找不到無漢字的英文段')


def t_en_fw(docs):
    p = _first_en(docs)
    p['t'] = p['t'][:20] + '，' + p['t'][20:]


def t_en_quote(docs):
    _first_en(docs)['t'] += ' he“dissolved”the'


def t_en_floor(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            for p in b['body']:
                p.pop('lang', None)


def t_en_ordinal(docs):
    _first_en(docs)['t'] += ' before the 16" century.'


def t_tail_digit(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '請兄清收各件木器設法賣。年。3'})


def t_page_misread(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            for n in b['editorNotes']:
                if n['text'].startswith('頁末收發註記'):
                    n['text'] = '貢' + n['text'][1:]
                    return


def t_page_misread2(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            for n in b['editorNotes']:
                if n['text'].startswith('頁首'):
                    n['text'] = n['text'].replace('頁首', '真首', 1)
                    return


def t_supplied_new(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '乙【虢】丙', 'ann': [{'type': 'supplied', 'start': 1, 'end': 4}]})


def t_supplied_noann(docs):
    for v in ('v1.json',):
        for b in docs[v].values():
            for p in b['body']:
                for a in list(p.get('ann', [])):
                    if a['type'] == 'supplied':
                        p['ann'].remove(a)
                        return


def t_datecode_day(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            for p in b['body']:
                for a in p.get('ann', []):
                    if a['type'] == 'dateCode':
                        a['day'] += 1
                        return


def t_confusable(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '弟血壓叉高，不能起坐。'})


def t_confusable2(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '得病至今已將句日，現已能起坐。'})


def t_sig_date(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '弟傅斯年敬上四月廿六日'})


def t_sig_date2(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '傅斯年謹上十二月十九日？'})


def t_gap_colon(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '每以未得與：先生一商之為憾。'})


def t_gap_colon_sig(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '弟斯年：廿一年九月十九日'})


def t_en_apos_note(docs):
    for b in docs['v1.json'].values():
        for p in b['body']:
            if p.get('lang') == 'en' and 'ann' not in p:
                p['t'] = p['t'] + " September 22, 1923'"
                return


def t_confusable3(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '做所同人知之甚悉，謹述各情。'})


def t_confusable4(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            for n in b['editorNotes']:
                n['text'] = n['text'] + '境前頁主'
                return


def t_person_initials(docs):
    for b in docs['v3.json'].values():
        for p in b['body']:
            for a in p.get('ann', []):
                if a['type'] == 'person' and a['form'] == 'L.C. Goodrich':
                    a['start'] += 5
                    a['form'] = p['t'][a['start']:a['end']]
                    return


def t_punct_pair(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '生來不多有如此悲觀傷心的時代也。！'})


def t_space_ann(docs):
    for b in docs['v1.json'].values():
        for p in b['body']:
            for a in p.get('ann', []):
                if a['type'] == 'honorificSpace':
                    a['end'] += 1
                    return


def t_confusable5(docs):
    lid, b, p = first_body(docs)
    b['body'].append({'t': '聞见將有西北之行。'})


def t_title_glue(docs):
    docs['index.json']['letters'][0]['heading'] = '傅斯年致 ZelligHarris'


def t_title_cjk_lat(docs):
    for e in docs['index.json']['letters']:
        if e['id'] == '1219':
            e['heading'] = '傅斯年致Zellig Harris'


def _para_adder(text):
    def f(docs):
        lid, b, p = first_body(docs)
        b['body'].append({'t': text})
    return f


# 2026-12-08（三續）：圈號與圈字母殘形、形近字、符號殘形的反向測試（各加一段殘形，--check 須報錯）
for name, text in [('圈號讀成漢字（日、月、旦、四、安）', '研究所的宗旨：日到處找新材料，②用新方法整理材料。'),
                   ('圈號讀成漢字（月接在①之後）', '其事業：①助有志者，月繼續已動手之工作。'),
                   ('圈字母讀成 @', '可分三部：@自然科學，b工業，©人文。'),
                   ('圈號讀成 ◎', '故今後所可辦到者，◎作一宣言，說明內政事項。'),
                   ('形近字：日下（目下）', '日下實在只有三百元，因退還之故。'),
                   ('形近字：未節（末節）', '未節所談，請另行酌辦。'),
                   ('形近字：間家（闔家）', '間家平安，請釋念。'),
                   ('形近字：土作（工作）', '（四）土作人員之薪給。'),
                   ('形近字：謹早（謹呈）', '專此，敬叩道安。謹早'),
                   ('形近字：若千（若干）', '請酌留若千冊，以備參考。'),
                   ('形近字：鏊理（整理）', '鏊理舊檔，費時甚久。'),
                   ('形近字：把掘（把握）', '此事尚無把掘，須待續商。'),
                   ('形近字：唔（晤）', '擬于下月唔面，詳談一切。'),
                   ('形近字：千上月（于上月）', '千上月未認定，應請核辦。'),
                   ('形近字：吳熱（決不熱）', '廣州夏天較長，吳熱過上海。'),
                   ('形近字：題日（題目）', '此一題日，須再斟酌。'),
                   ('祕書兼代行（示旁）', '歷史語言研究所秘書兼代行所長職務 傅斯年'),
                   ('三個以上符號連用', '請賜覆，，！至荷。'),
                   ('整段只有一個符號', "'"),
                   ('稱謂行末殘留註號（：！）', '子民、杏佛兩先生左右：！'),
                   ('署名日期後殘留註號（？）', '弟斯年 一月十四日？')]:
    run_tampered(name, _para_adder(text))

eq('兩字人名對齊空格', T.classify_space('四、劉 復先生為民間文藝組主任', 3), 'nameAlign')
eq('署名無敬辭接日期併段補空格', T.join_space('秘書兼代行所長職務 傅斯年', '中華民國十八年壹月十日'), True)

for name, fn in [('正文以註號加編者用語開段', t_note_para), ('正文以註號加行首自註開段', t_note_para2), ('整段是頁碼', t_pageno_para),
                 ('英文段含全形標點', t_en_fw), ('英文段引號緊貼字母', t_en_quote), ('英文段數低於下限', t_en_floor),
                 ('序數上標誤讀未改', t_en_ordinal),
                 ('段尾殘留註號數字', t_tail_digit), ('編按頁末辨讀成貢末', t_page_misread), ('編按頁首辨讀成真首', t_page_misread2),
                 ('英文段撇號為註號殘形', t_en_apos_note), ('英文人名漏首字母縮寫', t_person_initials), ('連續兩個標點', t_punct_pair), ('敬空標註區間不是單一空格', t_space_ann), ('形近字见（兄）', t_confusable5), ('函題西文名黏連', t_title_glue), ('函題中文緊接西文', t_title_cjk_lat), ('署名緊接日期', t_sig_date), ('敬空讀成冒號（與：先生）', t_gap_colon), ('署名與日期間的冒號', t_gap_colon_sig), ('署名緊接日期（帶問號）', t_sig_date2), ('形近字叉誤讀自又', t_confusable), ('形近字句日', t_confusable2), ('形近字做所（敝所）', t_confusable3), ('續前頁註標頭混入註文', t_confusable4), ('補字【】未登記的新字', t_supplied_new), ('補字【】缺 supplied 標註', t_supplied_noann), ('電報日期 day 與韻目表不符', t_datecode_day)]:
    run_tampered(name, fn)

for name, fn in [('校訂字未套上', t_glyph), ('incipit 缺', t_incipit), ('殘留撇號超上限', t_apos), ('引號不成對超上限', t_quotes),
                 ('人名區間錯位', t_person), ('未登記標註型別', t_type), ('註號指向不存在的編按', t_noteref),
                 ('檢索少一筆', t_search), ('舊 breaks 欄位', t_breaks), ('people 角色不在封閉集合', t_roles),
                 ('person id 不在權威檔', t_person_unknown), ('person 候選不足且未標 ambiguous', t_person_cand),
                 ('檢索缺 holding 層', t_search_layer), ('檢索 parties 與函目不符', t_search_party),
                 ('關係網邊型別不在封閉集合', t_net_type), ('關係網邊端點不存在', t_net_dangling), ('關係網邊無依據', t_net_ground)]:
    run_tampered(name, fn)


# 人物權威檔與書末兩表：把檢查讀的路徑換成竄改過的副本
def tamper_tsv(mod, attrs, name, fn):
    global N_REV
    N_REV += 1
    with tempfile.TemporaryDirectory() as d:
        saved = {a: getattr(mod, a) for a in attrs}
        try:
            for a in attrs:
                q = Path(d) / saved[a].name
                shutil.copy(saved[a], q)
                setattr(mod, a, q)
            fn({a: getattr(mod, a) for a in attrs})
            errs = mod.check(quiet=True) if 'quiet' in mod.check.__code__.co_varnames else _catch(mod.check)
        finally:
            for a, v in saved.items():
                setattr(mod, a, v)
        if not errs:
            fails.append(f'反向測試「{name}」：竄改後 --check 仍通過')


def _catch(f):
    try:
        f()
    except SystemExit:
        return ['exit']
    return []


def edit(path, old, new, count=1):
    t = path.read_text(encoding='utf-8')
    if old not in t:
        raise SystemExit(f'反向測試找不到要改的字串：{old[:30]}')
    path.write_text(t.replace(old, new, count), encoding='utf-8')


def _title_period(p):
    t = p['PNAMES'].read_text(encoding='utf-8').split('\n')
    i = next(i for i, l in enumerate(t) if '\t職務稱謂\t' in l and '\t1938-01-01\t' in l)
    t[i] = t[i].replace('\t1938-01-01\t', '\t1938年\t')
    p['PNAMES'].write_text('\n'.join(t), encoding='utf-8')


def _no_source(p):
    t = p['PNAMES'].read_text(encoding='utf-8').split('\n')
    i = next(i for i, l in enumerate(t) if '\t稱號\t' in l)
    c = t[i].split('\t')
    c[6] = ''
    t[i] = '\t'.join(c)
    p['PNAMES'].write_text('\n'.join(t), encoding='utf-8')


def _bad_type(p):
    t = p['PNAMES'].read_text(encoding='utf-8').split('\n')
    i = next(i for i, l in enumerate(t) if '\t稱號\t' in l)
    t[i] = t[i].replace('\t稱號\t', '\t綽號\t', 1)
    p['PNAMES'].write_text('\n'.join(t), encoding='utf-8')


def _dangling_pid(p):
    t = p['PNAMES'].read_text(encoding='utf-8').split('\n')
    i = next(i for i, l in enumerate(t) if l.startswith('P'))
    t[i] = 'P9999' + t[i][5:]
    p['PNAMES'].write_text('\n'.join(t), encoding='utf-8')


for name, fn in [('職務稱謂期間格式', _title_period), ('稱呼無出處', _no_source), ('稱呼類別不在封閉集合', _bad_type),
                 ('稱呼指向不存在的人', _dangling_pid)]:
    tamper_tsv(bp, ['PERSONS', 'PNAMES'], name, fn)


def _bm_star(p):
    t = p['OUT'].read_text(encoding='utf-8').split('\n')
    i = next(i for i, l in enumerate(t) if l.startswith('對照表\t') and '\t1\t\t' in l)
    c = t[i].split('\t')
    c[7] = '查無此人'
    t[i] = '\t'.join(c)
    p['OUT'].write_text('\n'.join(t), encoding='utf-8')


def _bm_support(p):
    t = p['OUT'].read_text(encoding='utf-8').split('\n')
    i = next(i for i, l in enumerate(t) if l.startswith('索引\t'))
    c = t[i].split('\t')
    c[10] = '?'
    t[i] = '\t'.join(c)
    p['OUT'].write_text('\n'.join(t), encoding='utf-8')


for name, fn in [('書末對照表＊而索引無此人', _bm_star), ('書末款目未裁定', _bm_support)]:
    tamper_tsv(bm, ['OUT'], name, fn)

for name, fn in [('原文改過而譯文 src_sha1 未更新', tt_orig_changed), ('src_sha1 填錯', tt_sha_bad),
                 ('譯文漏了 [註N]', tt_note_dropped), ('譯文多出原文沒有的 [註9]', tt_note_extra),
                 ('產物 tr 與譯文表不一致', tt_tr_diverged), ('tr 的 noteRef 指向不存在的編按', tt_tr_note_range),
                 ('tr.by 不是「本站譯」', tt_tr_by), ('檢索缺譯文層', tt_search_layer),
                 ('譯文表有對不到原文段的列', tt_row_dangling), ('譯文表欄位名不符', tt_header)]:
    run_tampered_tr(name, fn)
run_tampered_tr('缺譯只計數、不擋', tt_missing_ok, expect_ok=True)


for f in fails:
    print('✗', f)
if fails:
    print(f'test-fu-yizha-public：{len(fails)} 項失敗')
    sys.exit(1)
print(f'test-fu-yizha-public：通過（單元 {N_UNIT}、反向 {N_REV}）')
