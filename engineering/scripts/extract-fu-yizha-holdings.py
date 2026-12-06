#!/usr/bin/env python3
"""《傅斯年遺札》逐號抽典藏號候選（題下檔號與「取自／原載」來源註）。

輸出 data/materials/fu-sinian-yizha/holding-baseline/holding-candidates.tsv，未經人工裁定。
文字層快取在 data/materials/fu-sinian-yizha/text-layer/（不進版控）。
讀法只有 Acrobat 文字層一份，羅馬數字、冒號、連字號不可信；low 列與朱檔號須另核。
"""
import csv, re, subprocess, os, collections
from pathlib import Path
REPO=str(Path(__file__).resolve().parents[2])
LET=REPO+'/data/materials/fu-sinian-yizha/letters.tsv'
PDF=REPO+'/data/raw/books/fu-sinian-yizha-2011/傅斯年遺札-第%d卷-2011.pdf'
CACHE=REPO+'/data/materials/fu-sinian-yizha/text-layer'
OUT=REPO+'/data/materials/fu-sinian-yizha/holding-baseline/holding-candidates.tsv'

def pages(v):
    f=f'{CACHE}/v{v}.txt'
    if not os.path.exists(f):
        os.makedirs(CACHE,exist_ok=True)
        subprocess.run(['pdftotext','-layout',PDF%v,f],check=True)
    return open(f,encoding='utf-8').read().split('\f')   # index 0 = pdf page 1

rows=list(csv.DictReader(open(LET,encoding='utf-8'),delimiter='\t'))
PG={v:pages(v) for v in (1,2,3)}
def page(v,p): return PG[v][p-1] if 1<=p<=len(PG[v]) else ''

HEAD=re.compile(r'^\s{0,8}[\.．•*＊]{0,2}\s*(\d{1,4})\s*[·•丶．\.]\s*\S')
DANG=re.compile(r'[檔擋襠檜]\s*號\s*[：:．.]?')
def page_heads(v,q):
    lines=page(v,q).split('\n'); out=[]
    for i,l in enumerate(lines):
        m=HEAD.match(l)
        if not m: continue
        blk=[l]
        for l2 in lines[i+1:i+5]:
            if not l2.strip(): break
            blk.append(l2)
        txt=' '.join(x.strip() for x in blk)
        if re.search(r'年|致|呈|稿|電',txt[:80]):
            out.append((int(m.group(1)),q,i,txt))
    return out
HEADCACHE={}
def heads_for(v,q):
    if (v,q) not in HEADCACHE: HEADCACHE[(v,q)]=page_heads(v,q)
    return HEADCACHE[(v,q)]

DIG={'O':'0','I':'1','l':'1','|':'1','S':'5','B':'8','n':'1'}
RMAP={'I':'I','l':'I','1':'I','|':'I','!':'I','J':'I','T':'I','V':'V','v':'V','U':'V','Y':'V','X':'X'}
PMAP={'几':'元','兀':'元','血':'元','喦':'考','巧':'考'}
REST=re.compile(r'^([0-9OIl|SBn]+(?:-[0-9OIl|SBn]+)*)([a-dA-D]?)(.*)$')
def mapd(s):
    o=''.join(DIG.get(c,c) for c in s); return o,(o!=s)
def norm_item(it):
    s=re.sub(r'\s+','',it).replace('：',':')
    s=re.sub(r'[)）。，,.．•]+$','',s)
    s=re.sub(r'^[·•．.:;,\[\(（]+','',s)
    m=re.match(r'^([A-Za-z1|!]{1,4}):(.*)$',s)
    if m:
        pre=m.group(1); rom=''.join(RMAP.get(c,'?') for c in pre)
        clean_pre = pre in ('I','II','III','IV','V','VI','VII','VIII','IX','X')
        rm=REST.match(m.group(2))
        if rm and '?' not in rom and re.fullmatch(r'I{1,3}|IV|V',rom):
            d,ch=mapd(rm.group(1)); suf=rm.group(2).lower()
            low= ch or bool(rm.group(3)) or not clean_pre
            return 'fu',f'{rom}:{d}{suf}',low
        return 'fu',s,True
    m=re.match(r'^(\D)(.*)$',s)
    if m:
        pre=PMAP.get(m.group(1),m.group(1)); rm=REST.match(m.group(2))
        if pre in '元李昆補考京台雜' and rm:
            d,ch=mapd(rm.group(1)); suf=rm.group(2).lower()
            low= ch or bool(rm.group(3)) or m.group(1)!=pre
            return 'ihp',f'{pre}{d}{suf}',low
        if rm: return 'ihp',s,True
    return ('fu' if re.match(r'^[IVXlv1]',s) else 'ihp'),s,True
def norm_dang(raw):
    items=[x for x in re.split(r'[、,，;；]',raw) if x.strip()]
    res=[norm_item(x) for x in items] or [('ihp','',True)]
    kind=res[0][0]
    norm=','.join(r[1] for r in res)
    low=any(r[2] for r in res)
    return kind,norm,'low' if low else 'high'

# --- 腳註 ---
FN=re.compile(r'^\s{0,3}(?:[．＊•*]\s*)+\S|^\s{0,3}\S{0,3}\s*(取自|原載)')
HDR=re.compile(r'^\s*\S{0,2}\s*[傅嶧]?\S{0,4}遺?\S?札\s*[·•]?\s*$|^\s*[•·．]*\s*傅斯年\S札\s*[·•]?\s*$|^\s*[•·．]*\s*[一二三四五六七八九〇零]+\s*年\s*[·•]?\s*$')
def fn_blocks(txt):
    lines=['' if HDR.match(l) else l for l in txt.split('\n')]; out=[]; i=0
    while i<len(lines):
        l=lines[i]
        if FN.match(l) and re.match(r'^\S|^\s{1,3}\S',l) :
            blk=[l.strip()]; i+=1
            while i<len(lines) and lines[i].strip() and re.match(r'^\s',lines[i]) and not re.match(r'^\s*-\s*\d+\s*-\s*$',lines[i]) and not FN.match(lines[i]):
                blk.append(lines[i].strip()); i+=1
            out.append(' '.join(blk))
        else: i+=1
    return out
def canon(name):
    n=re.sub(r'\s+','',name)
    if '朱' in n and '檔' in n or '朱家' in n: return '朱家驊檔案','zhu'
    if ('南京' in n) or ('二' in n and '檔案' in n) or '史檔' in n: return '南京第二歷史檔案館','arch'
    if '胡適' in n and ('紀念' in n or '纪念' in n or '館' in n): return '中央研究院胡適紀念館','arch'
    if '檔案' in n or '檔' in n: return n,'arch'
    return n,'arch'
def pp_norm(s):
    s=re.sub(r'\s+','',s)
    m=re.search(r'(pp?)\.?([0-9OIl|SB\-]+)',s)
    if not m: return None,False
    d,ch=mapd(m.group(2)); return f'{m.group(1)}.{d}',ch
def parse_fn(b):
    t=re.sub(r'\s+','',b)
    if re.match(r'^[．＊•*]*本函',t) and '號' in t:
        items=re.findall(r'號[：:]([^)）]*)[)）]',t)
        rs=[norm_item(y) for x in items for y in re.split(r'[、,，;；]',x) if y.strip()]
        if rs:
            return dict(kind=rs[0][0],source='傅斯年檔案' if rs[0][0]=='fu' else '史語所檔案',raw='；'.join(items),norm=','.join(r[1] for r in rs),conf='low' if any(r[2] for r in rs) else 'high')
    if '原載' in t[:30] or '又載' in t[:40] or '提供' in t[:40]:
        if '原載' not in t:
            x='羅久芳女士提供' if '久芳' in t[:12] else t[:30]
            return dict(kind='published',source=re.sub(r'^[．＊•*]+','',x[:20]),raw=b,norm='',conf='low')
        x=t.split('原載',1)[1]
        nm=re.split(r'[（(，,。]',x,maxsplit=1)[0][:60]
        return dict(kind='published',source=nm,raw=b,norm='',conf='high')
    if '取自' not in t:
        return dict(kind='other-archive',source=re.sub(r'^[．＊•*]+','',t)[:40],raw=b,norm='',conf='low')
    x=t.split('取自',1)[1]
    m=re.match(r'^[「r“"『]?(.*?)[」J j』”"]',x)
    name_raw=m.group(1) if m else re.split(r'[（(。，]',x,maxsplit=1)[0]
    name,typ=canon(name_raw)
    m2=re.search(r'.號[：:](.*?)(?:[)）]|$)',t)
    num=m2.group(1) if m2 else ''
    if typ=='zhu':
        mz=re.search(r'朱[-－—~]+[0-9OIl|S]{2}[-－—~]*[0-9OIl|S]{3}[^)）]*',t)
        if mz: num=mz.group(0)
        if not num: return dict(kind='zhu-unnumbered',source=name,raw=b,norm='',conf='high')
        mm=re.match(r'^朱[-－—~]*([0-9OIl|S]+)[-－—~]*([0-9OIl|S]+)(.*)$',num)
        if mm:
            a,c1=mapd(mm.group(1)); c,c2=mapd(mm.group(2)); pp,c3=pp_norm(mm.group(3)) if mm.group(3) else (None,False)
            norm=f'301-01-{a}-{c}'+(f';{pp}' if pp else '')
            ok=len(a)==2 and len(c)==3 and not (c1 or c2 or c3) and (pp is not None)
            return dict(kind='zhu-numbered',source=name,raw=num,norm=norm,conf='high' if ok else 'low')
        return dict(kind='zhu-numbered',source=name,raw=num,norm='',conf='low')
    mm=re.match(r'^([0-9OIl|S]{3}-[0-9OIl|S]-[0-9OIl|S]{4}-[0-9OIl|S]{2})(.*)$',num)
    if mm:
        a,c1=mapd(mm.group(1)); pp,c3=pp_norm(mm.group(2)) if mm.group(2) else (None,False)
        return dict(kind='other-archive',source=name,raw=num,norm=a+(f';{pp}' if pp else ''),conf='low' if (c1 or c3 or not pp) else 'high')
    return dict(kind='other-archive',source=name,raw=num or b,norm='',conf='high' if num=='' and name else 'low')

# --- 逐號 ---
recs=[]   # 依檔案順序
for i,r in enumerate(rows):
    v=int(r['volume']); p=int(r['pdf_page'])
    main=r['id'].split('-')[0]; att='-' in r['id']
    rec=dict(id=r['id'],v=v,p=p,idx=i,att=att,toc=r['toc_text'],bp=r['book_page'],no=main,
             dang=None,fnotes=[],flags=[],hq=None)
    recs.append(rec)

# 標題對位：同一 (卷,頁) 的主號依序對該頁的標題行；數量不合時退回「號碼相同」
byvp0=collections.defaultdict(list)
for r in recs:
    if not r['att']: byvp0[(r['v'],r['p'])].append(r)
def apply_head(r,h):
    r['hq'],r['hline'],r['htext']=h[1],h[2],h[3]; r['hnum']=h[0]
    mm=DANG.search(h[3])
    if mm: r['dang']=re.sub(r'\s+',' ',h[3][mm.end():]).strip()
    else: r['marked']=True
for (v,p),rs in byvp0.items():
    hs=[h for h in heads_for(v,p) if any(abs(h[0]-int(r['no']))<=15 for r in rs)]
    if len(hs)>=len(rs):
        # 取最接近的連續 len(rs) 個：以號碼最接近第一號者為起點
        best=min(range(len(hs)-len(rs)+1),key=lambda k:sum(abs(hs[k+j][0]-int(rs[j]['no'])) for j in range(len(rs))))
        for j,r in enumerate(rs): apply_head(r,hs[best+j])
        for r in rs:
            if r['hnum']!=int(r['no']): r['flags'].append('printed-no-differs')
    else:
        # 少於：可能標題在下一頁
        hs2=hs+[h for h in heads_for(v,p+1) if any(abs(h[0]-int(r['no']))<=15 for r in rs)]
        if len(hs2)>=len(rs):
            for r,h in zip(rs,hs2): apply_head(r,h)
        else:
            for r in rs:
                m=[h for h in hs2 if h[0]==int(r['no'])]
                if m: apply_head(r,m[0])
                else: r['flags'].append('heading-not-found')

# 腳註分派：逐頁
byvp=collections.defaultdict(list)
for r in recs: byvp[(r['v'],r['p'])].append(r)
for v in (1,2,3):
    pgs=sorted({r['p'] for r in recs if r['v']==v})
    allp=range(min(pgs),max(pgs)+len(PG[v][max(pgs)-1:])+0)
    vrecs=[r for r in recs if r['v']==v]
    for P in range(min(pgs),len(PG[v])+1):
        blocks=fn_blocks(page(v,P))
        if not blocks: continue
        started=byvp.get((v,P),[])
        cont=[r for r in vrecs if r['p']<P]; cont=cont[-1] if cont else None
        # 若該頁的標題在下一頁才被找到（heading 在 p+1），視為尚未開始
        def starts_here(r): return r.get('hq')==P or (r['p']==P and r.get('hq') is None)
        st=[r for r in started if starts_here(r)]
        # 標題實際在 P 之後者不算
        later=[r for r in vrecs if r.get('hq') and r['hq']==P and r['p']<P]
        st=[r for r in vrecs if (r.get('hq')==P) or (r['p']==P and r.get('hq') is None and not r['att'])] + [r for r in started if r['att']]
        st=sorted(set(map(lambda r:r['idx'],st)))
        st=[vrecs_i for vrecs_i in (recs[k] for k in st)]
        if not st:
            if cont: [cont['fnotes'].append((b,'cont')) for b in blocks]
            continue
        # 該頁第一個標題之前是否有續頁正文（有則續頁的信可能有腳註）
        marked=[r for r in st if not r['att'] and r.get('dang') is None]
        N=len(blocks)
        if N==len(marked):
            for r,b in zip(marked,blocks): r['fnotes'].append((b,'ord'))
        elif N==len(marked)+1 and cont:
            for r,b in zip([cont]+marked,blocks): r['fnotes'].append((b,'ord'))
        else:
            tgt=marked[-1] if marked else (st[-1] if st else cont)
            for k,b in enumerate(blocks):
                t=(marked[k] if k<len(marked) else tgt)
                t['fnotes'].append((b,'guess')); t['flags'].append('fn-assign-guess')

# 產出
PRI={'fu':0,'ihp':1,'zhu-numbered':2,'zhu-unnumbered':3,'other-archive':4,'published':5,'none':9}
out=[]
for r in recs:
    cands=[]
    if r['dang'] is not None:
        parts=[x for x in re.split(r'[、,，;；]',r['dang']) if x.strip()]
        zp=[x for x in parts if '朱' in x]; op=[x for x in parts if '朱' not in x]
        if op or not zp:
            k,n,c=norm_dang('、'.join(op) if op else r['dang'])
            cands.append(dict(kind=k,raw='、'.join(op) if op else r['dang'],norm=n,source='傅斯年檔案' if k=='fu' else '史語所檔案',conf=c,flag=''))
        for x in zp:
            d=parse_fn('取自「朱家驊檔案」（檔號：'+x+'）'); d['flag']='heading'; cands.append(d)
    for b,how in r['fnotes']:
        d=parse_fn(b); d['flag']=how
        if how=='guess' : d['conf']='low'
        cands.append(d)
    if not cands:
        k='none';raw=norm=src='';conf='low' if not r['att'] else 'low'
        if 'heading-not-found' in r['flags']: conf='low'
        out.append([r['id'],'none','','','',r['p'],'low'])
        continue
    cands.sort(key=lambda d:PRI[d['kind']])
    c0=cands[0]
    conf=c0['conf']
    if r['att'] or 'heading-not-found' in r['flags']: conf='low'
    raw=' | '.join(re.sub(r'\s+',' ',d['raw']) for d in cands)
    norm=' | '.join(d['norm'] for d in cands)
    src=' | '.join(d['source'] for d in cands)
    out.append([r['id'],c0['kind'],raw,norm,src,r['p'],conf])
os.makedirs(os.path.dirname(OUT),exist_ok=True)
with open(OUT,'w',encoding='utf-8',newline='') as f:
    w=csv.writer(f,delimiter='\t'); w.writerow(['id','kind','raw','normalized','source_name','pdf_page','confidence']); w.writerows(out)
print(collections.Counter(o[1] for o in out)); print(collections.Counter(o[6] for o in out))
