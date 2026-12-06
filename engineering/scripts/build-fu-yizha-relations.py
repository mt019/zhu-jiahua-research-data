#!/usr/bin/python3
"""《傅斯年遺札》收發關係：函題拆發信人、收信人、動作；另標正文與編者註中與朱家驊有關的線索。

產物 data/materials/fu-sinian-yizha/relations.tsv（進版控），一函一列（含附件）：
  id            letters.tsv 的 id
  senders       發信人，「、」分隔；函題寫「等」者保留「等」
  act           致、覆、復、呈、呈報、代擬、擬；函題非書信（清單、文稿）寫空
  recipients    收信人
  zhu_role      朱家驊在函題中的角色：sender、co-sender、recipient、co-recipient；未出現寫空
  zhu_mentions  正文提到朱家驊的稱呼與次數（騮先 6；朱部長 1），取自 Vision 辨讀，未校
  cues          編者註中的轉交、覆函、批示線索（原文片段，「｜」分隔），未判定
  parse         函題拆解是否成功：ok、partial、none；nonletter 為非書信的主號（清單）
轉交、覆函的確切對象要讀原文判定，cues 只是候選；判定結果在 zhu-relations.tsv（人工層，限朱家驊相關各函；
evidence_found：1 引文見於本函辨讀稿、0 見不到、image 引文照原頁圖抄錄）。

用法：build-fu-yizha-relations.py 重建；--check 核每函一列、主號函題全數拆得出（附件可為 none）。
"""
import csv, re, sys, collections, importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAT = REPO / 'data/materials/fu-sinian-yizha'
OUT = MAT / 'relations.tsv'

ZHU_ALIAS = re.compile(r'朱家驊|騮先|騮公|騮兄|騮老|朱騮先|朱院長|朱部長|朱代院長|朱代部長|朱副院長|朱總幹事|朱校長|朱廳長|朱主席|朱委員長|朱主任|朱秘書長|朱祕書長')
# 朱先生、朱君、朱公可能另指朱希祖等，不入此表；其判定在 zhu-relations.tsv（zhu_role「非朱家驊」者保留為紀錄）
ACT = re.compile(r'^(.*?)(呈報|代擬|致|覆|復|呈|擬)(.*)$')
# 目次函題拆不出、依正文函題（頁圖核過）改拆者；非書信的主號
OVERRIDE = {'791': '傅斯年致何廉'}   # 目次漏印「致」，正文函題第 2 卷 PDF 617 頁作「傅斯年致何廉」
NONLETTER = {'1279'}                 # 旅費清單
CUE = re.compile(r'[^。]{0,20}(朱家驊批示|批示|轉交|轉呈|轉致|代轉|轉寄|本函(覆|復)|(覆|復)[^。]{0,15}(來電|來函)|附於|附在)[^。]{0,30}')


def tsv(p, raw=False):
    return list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t',
                               quoting=csv.QUOTE_NONE if raw else csv.QUOTE_MINIMAL))


def names(s):
    s = re.sub(r'（[^）]*）', '', s).strip()
    return [x.strip() for x in re.split(r'[、，,]', s) if x.strip()]


def is_zhu(n):
    return bool(ZHU_ALIAS.search(n))


def parse_heading(h):
    m = ACT.match(h)
    if not m or not m.group(1) and m.group(2) not in ('代擬', '擬'):
        return [], '', [], 'none'
    snd, act, rcp = names(m.group(1)), m.group(2), names(m.group(3))
    if act in ('代擬',):
        # 「代蔡元培擬…」：發信人缺，代擬對象在前
        pass
    ok = 'ok' if snd and rcp else 'partial'
    return snd, act, rcp, ok


def zhu_role(snd, rcp):
    if any(is_zhu(x) for x in snd):
        return 'sender' if len(snd) == 1 else 'co-sender'
    if any(is_zhu(x) for x in rcp):
        return 'recipient' if len(rcp) == 1 else 'co-recipient'
    return ''


def build():
    spec = importlib.util.spec_from_file_location('h', REPO / 'engineering/scripts/build-fu-yizha-holdings.py')
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    letters = tsv(MAT / 'letters.tsv')
    notes = collections.defaultdict(list)
    for n in tsv(MAT / 'editor-notes.tsv'):
        notes[n['id']].append(n['text'])
    bodies = {}
    for v in (1, 2, 3):
        seg = h.segment(v, [r for r in letters if r['volume'] == str(v)])
        for no, s in seg.items():
            bodies[str(no)] = ''.join(t for _, t in s['body'])
    out = []
    stats = collections.Counter()
    for r in letters:
        snd, act, rcp, ok = parse_heading(OVERRIDE.get(r['id']) or r['heading'] or r['toc_text'])
        if r['id'] in NONLETTER:
            ok = 'nonletter'
        role = zhu_role(snd, rcp)
        body = bodies.get(r['id'], '') if r['seq'] == '0' else ''
        zm = collections.Counter(ZHU_ALIAS.findall(body))
        cues = []
        for t in notes.get(r['id'], []):
            for m in CUE.finditer(t):
                cues.append(m.group(0).strip())
        out.append(dict(id=r['id'], senders='、'.join(snd), act=act, recipients='、'.join(rcp), zhu_role=role,
                        zhu_mentions='；'.join(f'{k} {v}' for k, v in zm.most_common()), cues='｜'.join(cues)[:400],
                        parse=ok))
        stats[ok] += 1
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]), delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    print('relations', len(out), dict(stats))
    print('zhu_role', collections.Counter(o['zhu_role'] for o in out))
    print('正文提到朱而函題無朱', sum(1 for o in out if o['zhu_mentions'] and not o['zhu_role']),
          '；有轉交覆函批示線索', sum(1 for o in out if o['cues']))


def check():
    letters = tsv(MAT / 'letters.tsv')
    R = tsv(OUT)
    errs = []
    if [r['id'] for r in R] != [r['id'] for r in letters]:
        errs.append('relations.tsv 與 letters.tsv 的 id 不一致')
    none = sum(1 for r in R if r['parse'] == 'none')
    main_none = [r['id'] for r in R if r['parse'] == 'none' and '-' not in r['id']]
    if main_none:   # 附件多為清單、文稿，可無收發；主號應全數拆得出
        errs.append(f'主號函題無法拆解：{main_none[:10]}')
    # zhu-relations.tsv（agent 與主對話判讀，人工層）：函題或正文涉及朱家驊的主號每封一列
    zf = MAT / 'zhu-relations.tsv'
    if zf.exists():
        Z = tsv(zf)
        need = {r['id'] for r in R if '-' not in r['id'] and (r['zhu_role'] or r['zhu_mentions'])}
        have = {r['id'] for r in Z}
        if need - have:
            errs.append(f'zhu-relations.tsv 缺：{sorted(need - have, key=int)[:10]}')
        for r in Z:
            if r['confidence'] not in ('high', 'low') or r['evidence_found'] not in ('0', '1', 'image') or not r['basis']:
                errs.append(f'zhu-relations.tsv {r["id"]} 欄位不全')
    # 本站編註 site-notes/<函號>.tsv：五類、anchor 須見於校訂稿 texts/<函號>.txt、出處不得空
    CATS = {'人物', '機構與職官', '時事與事件', '文獻與典故', '語詞與地名'}
    for f in sorted((MAT / 'site-notes').glob('*.tsv')):
        t = MAT / 'texts' / (f.stem + '.txt')
        body = t.read_text(encoding='utf-8') if t.exists() else ''
        for r in tsv(f, raw=True):
            if r['category'] not in CATS or not r['sources'].strip() or r['confidence'] not in ('high', 'low'):
                errs.append(f'{f.name} 第 {r["no"]} 條欄位不合')
            if r['anchor'] not in body:
                errs.append(f'{f.name} 第 {r["no"]} 條 anchor 不見於 {t.name}：{r["anchor"][:20]}')
    for e in errs:
        print('✗', e)
    print(f'relations --check：{len(R)} 列，parse none {none}，錯 {len(errs)}')
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    check() if '--check' in sys.argv else build()
