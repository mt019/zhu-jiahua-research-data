#!/usr/bin/env python3
"""把各處 bksy-records.json（全國報刊索引已取全文的紀錄，原件目錄不進版控）匯成進版控的
data/materials/bibliography/bksy-fetched.tsv，書目建置只讀這份。

用法：/usr/bin/python3 engineering/scripts/bib-import-bksy-fetched.py
新取一批報刊索引全文、寫了 bksy-records.json 之後跑一次；build-bibliography --check 會報漏匯的 id。
"""
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/materials/bibliography/bksy-fetched.tsv'
COLS = ['id', 'localText', 'sha256', 'title', 'author', 'publication', 'year', 'volume_issue', 'pages']


def main() -> None:
    rows = {}
    for f in sorted((ROOT / 'data/raw').rglob('bksy-records.json')):
        data = json.loads(f.read_text())
        recs = data if isinstance(data, list) else next((v for v in data.values() if isinstance(v, list)), [])
        for r in recs:
            local = (f.parent / r['file']).relative_to(ROOT).as_posix()
            if not (ROOT / local).exists():
                raise SystemExit(f'{f.relative_to(ROOT)}：{r["file"]} 不存在')
            rows[r['id']] = {'id': r['id'], 'localText': local, 'sha256': r.get('sha256', ''),
                             'title': r.get('title', ''), 'author': r.get('author', ''),
                             'publication': r.get('publication', ''), 'year': str(r.get('year', '') or ''),
                             'volume_issue': r.get('volume_issue', '') or '', 'pages': r.get('pages', '') or ''}
    if not rows:
        raise SystemExit('沒有讀到任何 bksy-records.json')
    with OUT.open('w', newline='') as fh:
        fh.write('# 由 engineering/scripts/bib-import-bksy-fetched.py 產生，勿手改\n')
        w = csv.DictWriter(fh, COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for k in sorted(rows):
            w.writerow({c: str(rows[k][c]).replace('\t', ' ').replace('\n', ' ') for c in COLS})
    print(f'{len(rows)} 筆寫入 {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
