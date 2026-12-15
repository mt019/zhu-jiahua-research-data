"""《遺札》二字稱呼誤標的候選清單：已連結（有 id、未標 ambiguous）的二字人物標註，後面不接敬稱，
而且「前一字＋稱呼首字」「稱呼末字＋後一字」或稱呼本身在詞典裡是常用詞者，逐處印出上下文，
交給人看圖判定；判定為一般詞者寫進 data/materials/register/ann-exclusions.tsv。

2026-12-15 第一次跑：3,679 處二字標註，已連結且詞典篩出 78 處，加上另按形統計逐形看過的一輪，
排除 46 列（自明日、草草不恭、虛心、貴公司、責任之類），連結 5,853 → 5,805。

用法：
  FU_PERSON_AUDIT=<scratch>/person-audit.json /usr/bin/python3 engineering/scripts/build-fu-yizha-public.py
  python3 engineering/scripts/audit-fu-two-char-names.py <scratch>/person-audit.json <詞典> [--min 50]
詞典用 jieba 的 dict.txt.big（繁體詞頻表，每行「詞 頻次 詞性」），不進版控：
  https://raw.githubusercontent.com/fxsjy/jieba/master/extra_dict/dict.txt.big
只列候選，不寫檔；候選清單為空不代表沒有誤標，詞典沒收的組合要另按形看。
"""
import json
import re
import sys

HONORIFIC = re.compile(r'^(先生|兄|吾兄|仁兄|學長|公|君|老|師|夫子|丈|翁|夫人)')


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    audit_path, dict_path = sys.argv[1], sys.argv[2]
    floor = int(sys.argv[sys.argv.index('--min') + 1]) if '--min' in sys.argv else 50
    freq = {}
    for line in open(dict_path, encoding='utf-8'):
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 2:
            freq[parts[0]] = int(parts[1])
    audit = json.load(open(audit_path, encoding='utf-8'))
    if not audit:
        sys.exit('人物標註清單是空的：先以 FU_PERSON_AUDIT 跑 build-fu-yizha-public.py')
    rows = []
    for x in audit:
        form = x['form']
        if len(form) != 2 or not x.get('id') or x.get('ambiguous'):
            continue
        ctx = x['context']
        hits = [i for i in range(len(ctx)) if ctx.startswith(form, i)]
        k = min(hits, key=lambda i: abs(i - 12))
        prev, nxt = (ctx[k - 1] if k else ''), ctx[k + 2:k + 5]
        if HONORIFIC.match(nxt):
            continue
        left, right, whole = freq.get(prev + form[0], 0), freq.get(form[1] + nxt[:1], 0), freq.get(form, 0)
        if left >= floor or right >= floor or whole >= 2 * floor:
            rows.append((form, int(str(x['letter']).split('-')[0]), x.get('name', ''), ctx.replace('\n', '')))
    for form, letter, name, ctx in sorted(rows):
        print(f'{form}\t{letter}\t{name}\t{ctx}')
    print(f'# 候選 {len(rows)} 處（已連結二字標註 {sum(1 for x in audit if len(x["form"]) == 2 and x.get("id") and not x.get("ambiguous"))} 處）', file=sys.stderr)


if __name__ == '__main__':
    main()
