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
        mutate(d)
        usage.D = d
        problems, _, summary = usage.build()
        usage.D = SRC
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


CASES = [
    ('全文檔不存在', missing_text, '全文檔不存在'),
    ('引用了目錄沒有的館藏號', unknown_id, '301-01-99-999'),
    ('例外表留著目錄已有的號碼', stale_exception, '現在目錄裡有了'),
    ('登記不寫館藏號而實際抽得到', false_noid, '撤掉 noIdReason'),
    ('一篇文獻都沒讀到', no_works, '看到 0 篇文獻'),
    ('目錄少了幾冊', short_catalog, 'meta 記'),
    ('形似館藏號而未登記', malformed_unregistered, '301-07-001-132'),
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
