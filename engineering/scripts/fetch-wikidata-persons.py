#!/usr/bin/python3
"""人物權威檔的外部識別碼：Wikidata Q 號，及其上的 VIAF（P214）、CBDB（P497）。

只取識別碼，不取稱呼形式與生平（人名、字號依原書與近史所人物系統）。
接受條件：以本名查 Wikidata（wbsearchentities，zh），候選須為人（P31 = Q5），且候選的中文標籤或別名之中，
有本人在 person-names.tsv 裡的另一個稱呼（字號、異名、外文名）；符合者恰一個才收，status=ok，basis 記對上的稱呼。
其餘記 status=none（查無）或 unverified（有同名候選而無稱呼可核），不填 Q 號。CBDB 只取 Wikidata 上的 P497，
不以姓名查 CBDB（2026-12-06 試查，同名異人：CBDB 74265「朱家驊」為 1854–1926 年人）。

可續跑：data/materials/register/wikidata.tsv 已有的本名跳過。請求間隔 1 秒，一般瀏覽器 User-Agent。
用法：fetch-wikidata-persons.py
"""
import csv, json, subprocess, sys, time, urllib.parse, re, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REG = REPO / 'data/materials/register'
OUT = REG / 'wikidata.tsv'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
FIELDS = ['name', 'status', 'wikidata', 'viaf', 'cbdb', 'basis', 'fetched']


def tsv(p):
    if not p.exists():
        return []
    return list(csv.DictReader((l for l in open(p, encoding='utf-8') if not l.startswith('#')),
                               delimiter='\t', quoting=csv.QUOTE_NONE))


def get(url):
    for wait in (0, 10, 30):
        time.sleep(wait)
        r = subprocess.run(['curl', '-s', '--max-time', '40', '-A', UA, url], capture_output=True)
        try:
            return json.loads(r.stdout.decode('utf-8'))
        except ValueError:
            continue      # 限流時回 HTML 錯誤頁
    return None


def claim(e, p):
    for c in e.get('claims', {}).get(p, []):
        v = c.get('mainsnak', {}).get('datavalue', {}).get('value')
        if v:
            return v['id'] if isinstance(v, dict) and 'id' in v else str(v)
    return ''


def main():
    persons = tsv(REG / 'persons.tsv')
    forms = {}
    for x in tsv(REG / 'person-names.tsv'):
        if x['type'] != '本名':
            forms.setdefault(x['person_id'], set()).add(x['form'])
    done = {r['name']: r for r in tsv(OUT)}
    todo = [p for p in persons if p['name'] not in done]
    print(f'人物 {len(persons)}，待查 {len(todo)}', flush=True)
    for i, p in enumerate(todo):
        lang = 'en' if p['kind'] == '外文' else 'zh'
        q = urllib.parse.urlencode(dict(action='wbsearchentities', search=p['name'], language=lang, uselang=lang,
                                        format='json', limit=7, type='item'))
        d = get('https://www.wikidata.org/w/api.php?' + q)
        row = dict(name=p['name'], status='none', wikidata='', viaf='', cbdb='', basis='', fetched=datetime.date.today().isoformat())
        ids = [s['id'] for s in (d or {}).get('search', [])]
        if d is None:
            print(f'  {p["name"]}：連線失敗，下次續跑', flush=True)
            time.sleep(5)
            continue
        if ids:
            got = get('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode(dict(
                action='wbgetentities', ids='|'.join(ids), props='labels|aliases|claims', format='json')))
            if got is None:
                print(f'  {p["name"]}：取條目失敗，下次續跑', flush=True)
                continue
            ents = got.get('entities', {})
            ok = []
            humans = 0
            for qid, e in ents.items():
                if claim(e, 'P31') != 'Q5':
                    continue
                labels = {v['value'] for v in e.get('labels', {}).values()}
                if p['name'] not in labels:
                    continue
                humans += 1
                al = labels | {v['value'] for vs in e.get('aliases', {}).values() for v in vs}
                hit = sorted(f for f in forms.get(p['id'], ()) if f in al and len(f) >= 2)
                if hit:
                    ok.append((qid, e, hit))
            if len(ok) == 1:
                qid, e, hit = ok[0]
                row.update(status='ok', wikidata=qid, viaf=claim(e, 'P214'), cbdb=claim(e, 'P497'),
                           basis='Wikidata 別名含' + '、'.join(hit[:3]))
            elif humans:
                row.update(status='unverified', basis=f'同名之人 {humans} 筆，無稱呼可核或不止一筆相合')
        done[p['name']] = row
        with open(OUT, 'w', encoding='utf-8', newline='') as f:
            f.write('# 人物外部識別碼（fetch-wikidata-persons.py）。status：ok 已核（basis 寫核對所據）、unverified 有同名之人而未能核、none 查無。只有 ok 列進 persons.tsv。\n')
            w = csv.DictWriter(f, FIELDS, delimiter='\t', quoting=csv.QUOTE_NONE, lineterminator='\n')
            w.writeheader()
            w.writerows(done.values())
        if i % 50 == 0:
            print(f'  {i + 1}/{len(todo)} {p["name"]} {row["status"]}', flush=True)
        time.sleep(1)
    print('完成', flush=True)


if __name__ == '__main__':
    main()
