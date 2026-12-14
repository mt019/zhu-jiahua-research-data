#!/usr/bin/env python3
"""補書目排序用的筆畫表 data/materials/bibliography/strokes.tsv。

用法：/usr/bin/python3 engineering/scripts/bib-strokes.py <字串>…
      /usr/bin/python3 engineering/scripts/bib-strokes.py --from-check   # 讀 build-bibliography --check 報的缺字

筆畫取臺灣教育部《重編國語辭典修訂本》計法。母本是 Unihan 的 kTotalStrokes，部首以變形出現者
（艹 4、辶 4、阝 3、礻 5）照 Trust_Thesis 主稿/tests/make-bib-sortkeys.py 的規則重算；OVERRIDE 收逐字
對教育部辭典核過的字。建置只讀 strokes.tsv，Unihan 母本只在補字時要用。
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/materials/bibliography/strokes.tsv'
SRC = pathlib.Path.home() / 'Documents/NTU/1141/1141_Nominee_Data/reference/Unihan_IRGSources.txt'
PAT = re.compile(r'U\+([0-9A-F]+)\s+kTotalStrokes\s+(\d+)')
RS = re.compile(r'U\+([0-9A-F]+)\s+kRSUnicode\s+(.+)')
TW_COMP = {140: 4, 162: 4, 163: 3, 170: 3, 113: 5}
OVERRIDE = {}


def unihan() -> dict:
    if not SRC.exists():
        raise SystemExit(f'找不到 Unihan 母本：{SRC}')
    strokes, rs = {}, {}
    for line in SRC.read_text(errors='ignore').splitlines():
        m = PAT.search(line)
        if m:
            strokes[chr(int(m.group(1), 16))] = int(m.group(2))
            continue
        m = RS.search(line)
        if m:
            rs[chr(int(m.group(1), 16))] = re.findall(r"(\d+)'*\.(-?\d+)", m.group(2))
    for ch, pairs in rs.items():
        for rad, extra in pairs:
            rad, extra = int(rad), int(extra)
            if ch in strokes and extra > 0 and rad in TW_COMP:
                strokes[ch] = TW_COMP[rad] + extra
                break
    strokes.update(OVERRIDE)
    return strokes


def main() -> None:
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    if args == ['--from-check']:
        r = subprocess.run(['node', 'engineering/scripts/build-bibliography.mjs', '--check'],
                           cwd=ROOT, capture_output=True, text=True)
        m = re.search(r'筆畫表缺字：(\S+)', r.stdout + r.stderr)
        if not m:
            print('檢查沒有報缺字')
            return
        args = [m.group(1)]
    table = {}
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            if line and not line.startswith('#'):
                ch, n = line.split('\t')
                table[ch] = int(n)
    want = {ch for s in args for ch in s if '㐀' <= ch <= '鿿' and ch not in table}
    if not want:
        print('筆畫表已有這些字')
        return
    strokes = unihan()
    missing = sorted(ch for ch in want if ch not in strokes)
    if missing:
        raise SystemExit(f'Unihan 查不到：{"".join(missing)}，逐字查教育部辭典後寫進 OVERRIDE')
    for ch in want:
        table[ch] = strokes[ch]
    lines = ['# 由 engineering/scripts/bib-strokes.py 產生；筆畫依教育部《重編國語辭典修訂本》計法，勿手改',
             *(f'{ch}\t{table[ch]}' for ch in sorted(table))]
    OUT.write_text('\n'.join(lines) + '\n')
    print(f'補 {len(want)} 字，表內共 {len(table)} 字')


if __name__ == '__main__':
    main()
