#!/usr/bin/env python3
"""build-archive-usage.py 的負向測試：故意弄壞輸入，每一種都要被報出來。

複製 data/derived/archive-usage 到暫存目錄，逐項改壞後呼叫 build()，看 problems 裡有沒有對應的那一句。
接在 npm run validate 裡，通過時只印一行。
"""
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('usage', ROOT / 'engineering/scripts/build-archive-usage.py')
usage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(usage)
SRC = ROOT / 'data/derived/archive-usage'


def run(mutate):
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / 'archive-usage'
        shutil.copytree(SRC, d)
        raw_saved = usage.RAW_DETAILS
        usage.RAW_DETAILS = d / 'no-raw-details.jsonl.gz'  # 不讀本機原始檔，個別測試自己造
        mutate(d)
        usage.D = d
        problems, _, summary = usage.build()
        usage.D = SRC
        usage.RAW_DETAILS = raw_saved
        return problems, summary


def works(d):
    return json.loads((d / 'citing-works.json').read_text())


def put_works(d, w):
    (d / 'citing-works.json').write_text(json.dumps(w, ensure_ascii=False))


def missing_text(d):
    w = works(d)
    w['works'].append({'id': 'ghost-2099', 'cite': '測試', 'text': 'data/raw/articles/不存在.txt'})
    put_works(d, w)


def unknown_id(d):
    with open(d / 'citations-manual.tsv', 'a') as f:
        f.write('si-kaiguo-2022\t301-01-99-999\t\t測試件\t1948\t測試\n')


def stale_ocr_fix(d):
    with open(d / 'ocr-corrections.tsv', 'a') as f:
        f.write('huang-lian-2010\t1\t底稿裡沒有的字串甲乙丙\t甲乙丙\t測試\n')


def stale_exception(d):
    with open(d / 'unmatched-ids.tsv', 'a') as f:
        f.write('301-01-23-769\t\t目錄裡有的號碼，例外表不該留\n')


def false_noid(d):
    w = works(d)
    for x in w['works']:
        if x['id'] == 'li-dingrong-2021':
            x['noIdReason'] = '測試：其實有館藏號'
    put_works(d, w)


def no_works(d):
    put_works(d, {'works': []})


def short_catalog(d):
    f = d / 'catalog-301.jsonl'
    lines = f.read_text().splitlines()
    f.write_text('\n'.join(lines[:-5]) + '\n')


def malformed_unregistered(d):
    f = d / 'citations-manual.tsv'
    keep = [x for x in f.read_text().splitlines() if '301-07-001-132' not in x]
    f.write_text('\n'.join(keep) + '\n')


def old_ids_short(d):
    f = d / 'old-ids-301.tsv'
    lines = f.read_text().splitlines()
    f.write_text('\n'.join(lines[:-5]) + '\n')


def old_id_unknown(d):
    # 一篇以舊檔號引檔的假文獻，號碼 999-9 不在對照裡
    p = d / 'old-id-probe.txt'
    p.write_text('〈測試件〉1942年4月8日，《朱檔》函號999-9。' + '測試正文。' * 120)
    w = works(d)
    w['works'].append({'id': 'old-id-probe', 'cite': '測試', 'text': str(p)})
    put_works(d, w)


def stale_old_exception(d):
    # 例外表登了一個沒有任何文獻引用的舊函號
    with open(d / 'unmatched-ids.tsv', 'a') as f:
        f.write('函號998-8\t\t測試：沒有文獻引用\n')


def old_exception_now_mapped(d):
    # 例外表登了一個對照表其實有的舊函號（130-2 即 301-01-07-002）
    with open(d / 'unmatched-ids.tsv', 'a') as f:
        f.write('函號130-2\t\t測試：對照表有\n')


def raw_details_truncated(d):
    # 詳目原始檔只有兩冊、且末段沒有收尾（兩支同時追加或抓取被殺都是這個長相）
    import gzip
    p = d / 'details.jsonl.gz'
    blob = gzip.compress(b'{"id": "301-01-01-001"}\n{"id": "301-01-01-002"}\n')
    p.write_bytes(blob[:-12])
    usage.RAW_DETAILS = p


CASES = [
    ('OCR 修正表過期', stale_ocr_fix, 'ocr-corrections.tsv'),
    ('全文檔不存在', missing_text, '全文檔不存在'),
    ('引用了目錄沒有的館藏號', unknown_id, '301-01-99-999'),
    ('例外表留著目錄已有的號碼', stale_exception, '現在目錄裡有了'),
    ('登記不寫館藏號而實際抽得到', false_noid, '撤掉 noIdReason'),
    ('一篇文獻都沒讀到', no_works, '看到 0 篇文獻'),
    ('目錄少了幾冊', short_catalog, 'meta 記'),
    ('形似館藏號而未登記', malformed_unregistered, '301-07-001-132'),
    ('舊檔號對照少了幾冊', old_ids_short, 'old-ids-301.tsv 有'),
    ('引用的舊檔號對不到冊', old_id_unknown, '舊檔號 999-9'),
    ('例外表的舊函號已無引用', stale_old_exception, '函號998-8 已沒有文獻引用'),
    ('例外表的舊函號對照表已有', old_exception_now_mapped, '函號130-2 現在對照表裡有了'),
    ('詳目原始檔截斷', raw_details_truncated, 'details.jsonl.gz 讀到第'),
]


def main():
    base, s = run(lambda d: None)
    if base:
        sys.exit('未改壞的輸入就有問題，先修好再跑負向測試：\n  ' + '\n  '.join(base))
    failed = []
    for name, mutate, needle in CASES:
        problems, summary = run(mutate)
        ok = any(needle in p for p in problems)
        if not ok:
            failed.append(f'{name}：沒有被報出來（problems={problems[:3]}）')
    if failed:
        sys.exit('archive-usage 負向測試失敗：\n  ' + '\n  '.join(failed))
    print(f'archive-usage 負向測試：{len(CASES)} 項都被報出來')


if __name__ == '__main__':
    main()
