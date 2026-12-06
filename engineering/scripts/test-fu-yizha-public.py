#!/usr/bin/python3
"""fu_yizha_text.py 的單元測試，與 build-fu-yizha-public.py --check 的反向測試（竄改產物副本，檢查須報錯）。接 validate。"""
import copy, importlib.util, json, shutil, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import fu_yizha_text as T  # noqa: E402

spec = importlib.util.spec_from_file_location('pub', HERE / 'build-fu-yizha-public.py')
pub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pub)

fails = []


def eq(name, got, want):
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
eq('頁眉殘片', T.strip_runhead('•傅斯年遺札•附：捐款分配試算表')[0], '附：捐款分配試算表')

# ---------- 反向 ----------
base = pub.OUT


def run_tampered(name, fn):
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


def t_search(docs):
    docs['search.json']['records'].pop()


def t_breaks(docs):
    _, _, p = first_body(docs)
    p['breaks'] = [[0, 1]]


def t_roles(docs):
    e = next(e for e in docs['index.json']['letters'] if e['people'])
    e['people'][0]['roles'] = ['author']


def t_glyph(docs):
    for v in ('v1.json', 'v2.json', 'v3.json'):
        for b in docs[v].values():
            for n in b['editorNotes']:
                n['text'] = n['text'].replace('朱逷先', '朱邊先')


for name, fn in [('校訂字未套上', t_glyph), ('incipit 缺', t_incipit), ('殘留撇號超上限', t_apos), ('引號不成對超上限', t_quotes),
                 ('人名區間錯位', t_person), ('未登記標註型別', t_type), ('註號指向不存在的編按', t_noteref),
                 ('檢索少一筆', t_search), ('舊 breaks 欄位', t_breaks), ('people 角色不在封閉集合', t_roles)]:
    run_tampered(name, fn)

for f in fails:
    print('✗', f)
if fails:
    print(f'test-fu-yizha-public：{len(fails)} 項失敗')
    sys.exit(1)
print('test-fu-yizha-public：通過（單元 22、反向 10）')
