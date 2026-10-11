#!/usr/bin/env python3
"""聯合百科「台灣學術經典」（p.udpweb.com）的全文檢索與取件。

臺大校園網段（140.112.0.0/16）以 IP 取得 JWT，不必帳密；憑證 15 分鐘到期，401 時自動重取。
2026-10-11 實測於《傳記文學》（setsn=bio）：

    udpweb-fetch.py search 朱騮先              # 全文檢索，翻完所有頁，存 search_<詞>.json
    udpweb-fetch.py vols bio                   # 卷期清單（volno、pubtime、metano）
    udpweb-fetch.py get bio0020020004 ...      # 取件：meta.json、txt（資料庫自打的全文）、pdf（影像檔，無文字層）
    udpweb-fetch.py status                     # 下載額度（download_limit 為 -1 即不限）

端點：POST /udpes/api/auth/ip；POST /udpes/api/qq（setsn 要給陣列，給字串回 500；fields 不帶）；
GET /udpes/api/j/<setsn>/vols；GET /udpes/api/aa/<metano>（multipart/form-data，欄位 meta、contents、images、pdf）。
/udpes/api/j/<metano>/iartis 對 metano 與數字 id 都回空陣列，期的目次改由檢索結果的 metano 推：
同一期各篇的 metano 前十碼相同，末四碼是篇序，逐號取到 meta 為止。
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

BASE = "https://p.udpweb.com/udpes/api"
OUT = os.environ.get("UDPWEB_OUT", os.getcwd())
TOKEN_FILE = os.path.join(OUT, ".udpweb-token")


def auth():
    req = urllib.request.Request(BASE + "/auth/ip", data=b"{}",
                                 headers={"Content-Type": "application/json"}, method="POST")
    j = json.load(urllib.request.urlopen(req, timeout=60))
    with open(TOKEN_FILE, "w") as f:
        f.write(j["access_token"])
    return j["access_token"]


def token():
    try:
        return open(TOKEN_FILE).read().strip()
    except OSError:
        return auth()


def call(path, body=None, raw=False, retry=True):
    headers = {"Authorization": "Bearer " + token()}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=headers,
                                 method="POST" if body is not None else "GET")
    try:
        resp = urllib.request.urlopen(req, timeout=120)
        b = resp.read()
        return (b, resp.headers.get("Content-Type")) if raw else json.loads(b)
    except urllib.error.HTTPError as e:
        if e.code == 401 and retry:
            auth()
            return call(path, body, raw, False)
        raise


def search(q, setsn="bio", batch=50):
    hits, frm = [], 0
    while True:
        j = call("/qq", {"q": q, "load_from": frm, "batch": batch, "setsn": [setsn], "lang": "zh-TW"})
        page = j["hits"]["hits"]
        total = j["hits"]["total"]["value"]
        hits += page
        frm += batch
        if not page or frm >= total:
            return total, hits
        time.sleep(1)


def get(metano):
    b, ct = call(f"/aa/{metano}", raw=True)
    boundary = re.search(r"boundary=(\S+)", ct).group(1).encode()
    parts = {}
    for p in b.split(b"--" + boundary):
        m = re.search(rb'name="([^"]+)"', p)
        if m and b"\r\n\r\n" in p:
            parts[m.group(1).decode()] = p.split(b"\r\n\r\n", 1)[1].rstrip(b"\r\n")
    meta = json.loads(parts["meta"].decode()) if "meta" in parts else {}
    return meta, parts.get("contents", b""), parts.get("pdf")


def main(argv):
    cmd = argv[1]
    if cmd == "status":
        print(call("/download_pdf/status"))
    elif cmd == "vols":
        j = call(f"/j/{argv[2]}/vols")
        for v in j["vols"]:
            print(v["volno"], v["pubtime"], v["metano"])
    elif cmd == "search":
        q = argv[2]
        total, hits = search(q, argv[3] if len(argv) > 3 else "bio")
        with open(os.path.join(OUT, f"search_{q}.json"), "w") as f:
            json.dump({"q": q, "total": total, "hits": hits}, f, ensure_ascii=False, indent=1)
        print(q, "total", total, "got", len(hits))
        for h in hits:
            s = h["_source"]
            print(s["metano"], s["volno"], s["pubtime"], "|", s["title"], "|", s.get("authors"))
    elif cmd == "get":
        for mid in argv[2:]:
            meta, txt, pdf = get(mid)
            if not meta:
                print(mid, "no meta")
                continue
            with open(os.path.join(OUT, f"{mid}.meta.json"), "w") as f:
                json.dump(meta, f, ensure_ascii=False, indent=1)
            with open(os.path.join(OUT, f"{mid}.txt"), "wb") as f:
                f.write(txt)
            if pdf:
                with open(os.path.join(OUT, f"{mid}.pdf"), "wb") as f:
                    f.write(pdf)
            print(mid, meta.get("VOLNO"), meta.get("AUTHOR"), meta.get("TITLE"), len(txt), len(pdf or b""))
            time.sleep(2)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
