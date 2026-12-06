#!/usr/bin/python3
"""近史所「近現代人物資訊整合系統」逐名查詢，原始回應存 data/raw/web/mhpeople/<名>.html（不進版控），
抽出的本名、peopleId、異名寫 data/materials/register/mhpeople.tsv（進版控）。

查詢 result.php?peopleName=<名>&searchType=1，只收完整本名；查無者回空頁，不存原檔，只在 mhpeople.tsv 記 status=none。
可續跑：mhpeople.tsv 已有的名字跳過（--refetch 例外）；每查一名就追加一列。請求間隔 2 秒，一般瀏覽器 User-Agent。

用法：fetch-mhpeople.py 名單檔（一行一名）
      fetch-mhpeople.py --extract   只從已存的原檔重抽 mhpeople.tsv 的 aliases（不連網）
      fetch-mhpeople.py --book23 名1 名2 …   取《國民政府職官年表（1925-49）》細目（書碼 23），原檔存 <名>.book23.html，
                                   逐筆寫 data/materials/register/mhpeople-offices.tsv（name、date、office、action、page、remark）
"""
import csv, html, re, subprocess, sys, time, datetime, urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / 'data/raw/web/mhpeople'
OUT = REPO / 'data/materials/register/mhpeople.tsv'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
FIELDS = ['name', 'status', 'people_id', 'name_main', 'aliases', 'fetched']


def parse(s):
    m1 = re.search(r'id="nameData1">([^<]*)', s)
    m2 = re.search(r'id="nameData2">([^<]*)', s)
    if not m1 or not m1.group(1).strip():
        return None
    main, _, pid = html.unescape(m1.group(1)).strip().partition('#')
    aliases = [a.strip() for a in html.unescape(m2.group(1) if m2 else '').split('　') if a.strip()]
    return main.strip(), pid.strip(), aliases


def load():
    if not OUT.exists():
        return {}
    return {r['name']: r for r in csv.DictReader(open(OUT, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)}


def write(rows):
    with open(OUT, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, FIELDS, delimiter='\t', quoting=csv.QUOTE_NONE, lineterminator='\n')
        w.writeheader()
        for k in sorted(rows):
            w.writerow(rows[k])


def fetch(name):
    url = 'https://mhdb.mh.sinica.edu.tw/mhpeople/result.php?' + urllib.parse.urlencode({'peopleName': name, 'searchType': 1})
    r = subprocess.run(['curl', '-s', '--max-time', '40', '-A', UA, url], capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', errors='replace')


OFFICES = REPO / 'data/materials/register/mhpeople-offices.tsv'


def parse_book23(s):
    cells = [html.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', s, re.S)]
    out = []
    for i in range(0, len(cells) - 5, 6):
        d, office, nm, act, page, rem = cells[i:i + 6]
        if re.match(r'^\d{4}', d):
            out.append(dict(date=d, office=re.sub(r'\s+', ' ', office.replace('\u3000', ' ')), action=act, page=page, remark=rem))
    return out


def book23(names):
    rows = load()
    have = []
    if OFFICES.exists():
        have = list(csv.DictReader(open(OFFICES, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))
    done = {r['name'] for r in have}
    idx = RAW / 'index' '.md'
    for n in names:
        if n in done:
            continue
        r = rows.get(n)
        if not r or r['status'] != 'ok':
            print(f'  {n}：mhpeople.tsv 無 peopleId，先查本名'); continue
        page = (RAW / f'{n}.html').read_text(encoding='utf-8')
        m = re.search(r'class="bookDataBookname"[^>]*book="23" data="([^"]*)"', page)
        if not m:
            print(f'  {n}：該人無職官年表'); have.append(dict(name=n, date='', office='（職官年表無此人）', action='', page='', remark='')); continue
        dl = m.group(1).split(',')[-1]
        res = subprocess.run(['curl', '-s', '--max-time', '40', '-A', UA, '-e', 'https://mhdb.mh.sinica.edu.tw/mhpeople/result.php',
                              '--data-urlencode', 'book=23', '--data-urlencode', f'dataList={dl}', '--data-urlencode', f'peopleId={r["people_id"]}',
                              'https://mhdb.mh.sinica.edu.tw/mhpeople/giveBookData.php'], capture_output=True)
        body = res.stdout.decode('utf-8', errors='replace')
        (RAW / f'{n}.book23.html').write_text(body, encoding='utf-8')
        with open(idx, 'a', encoding='utf-8') as f:
            f.write(f'| {n}.book23.html | POST https://mhdb.mh.sinica.edu.tw/mhpeople/giveBookData.php book=23 dataList=（該書最末一個 dataList）peopleId={r["people_id"]} | {datetime.date.today().isoformat()} |\n')
        got = parse_book23(body)
        have += [dict(name=n, **g) for g in got]
        print(f'  {n}：{len(got)} 筆')
        time.sleep(2)
    with open(OFFICES, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, ['name', 'date', 'office', 'action', 'page', 'remark'], delimiter='\t', quoting=csv.QUOTE_NONE, lineterminator='\n')
        w.writeheader()
        w.writerows(have)


def main():
    if '--book23' in sys.argv:
        return book23(sys.argv[sys.argv.index('--book23') + 1:])
    rows = load()
    if '--extract' in sys.argv:
        for name, r in rows.items():
            p = RAW / f'{name}.html'
            if p.exists():
                got = parse(p.read_text(encoding='utf-8'))
                if got:
                    r.update(status='ok', name_main=got[0], people_id=got[1], aliases='｜'.join(got[2]))
        write(rows)
        return
    names = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]
    todo = [n for n in names if n not in rows or '--refetch' in sys.argv]
    print(f'名單 {len(names)}，待查 {len(todo)}', flush=True)
    idx = RAW / 'index.md'
    for i, n in enumerate(todo):
        code, s = fetch(n)
        today = datetime.date.today().isoformat()
        if code != 0 or 'nameData' not in s and len(s) < 500:
            print(f'  {n}：連線失敗（{code}），下次續跑', flush=True)
            time.sleep(5)
            continue
        got = parse(s)
        if got:
            (RAW / f'{n}.html').write_text(s, encoding='utf-8')
            rows[n] = dict(name=n, status='ok', people_id=got[1], name_main=got[0], aliases='｜'.join(got[2]), fetched=today)
            with open(idx, 'a', encoding='utf-8') as f:
                f.write(f'| {n}.html | https://mhdb.mh.sinica.edu.tw/mhpeople/result.php?peopleName={n}&searchType=1（查詢頁，異名與來源書目） | {today} |\n')
        else:
            rows[n] = dict(name=n, status='none', people_id='', name_main='', aliases='', fetched=today)
        write(rows)
        if i % 25 == 0:
            print(f'  {i + 1}/{len(todo)} {n} {rows[n]["status"]}', flush=True)
        time.sleep(2)
    print('完成', flush=True)


if __name__ == '__main__':
    main()
