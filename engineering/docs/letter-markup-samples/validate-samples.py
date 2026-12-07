#!/usr/bin/env python3
"""letter-markup/0.1 樣本的自檢（草案階段；規格見上層 letter-markup-spec-draft.md 第 11 節）。
用法：python3 validate-samples.py [檔...]；無參數時檢本目錄全部 *.json。退出碼 0 為全過。
只讀樣本檔本身：文字層取檔內的 body 與 editorNotes，不連資料倉。
"""
import json,re,sys,glob,os
from collections import Counter
TYPES={'docNumber','opener','telegramHead','addressLine','salute','appellation','ticheng','openingFormula','closer','closingFormula','wish','addresseeTail','enclosureNote','postscript','signed','selfTerm','signature','endTerm','dateline','attachment','field','section','endorsement','authorNote','honorSpace','org','place','post','work','table'}
REQ={'docNumber':['kind'],'telegramHead':['priority','toPlace'],'addressLine':['recipient'],'salute':['addressee'],
 'appellation':['addressee','parts','termClass'],'ticheng':['form','norm','class'],'openingFormula':['form'],'closingFormula':['form'],'wish':['form','norm'],
 'addresseeTail':['addressee'],'enclosureNote':['targets'],'postscript':['position'],'selfTerm':['form','position'],'endTerm':['position'],
 'dateline':['printed','calendar','precision'],'attachment':['attId','label','docForm'],'field':['key','label'],'section':['key','label'],
 'endorsement':['kind'],'honorSpace':['char','print','orig','honored','honoredClass'],'authorNote':['place','resp'],'org':['norm'],'place':['norm'],'post':['title'],'work':['kind'],'table':['tableId']}
TYPE_ENUM={('authorNote','place'):{'lineHead','pageHead','lineEnd','interlinear','margin','parenthetical'},('authorNote','resp'):{'author','copyist','scribe'},('endorsement','place'):{'head','foot','margin','interlinear','inline'}}
ENUM={'orig':{'unchecked','space','raise1','raise2','lineStart','none'},'honoredClass':{'addressee','act','third'},'termClass':{'brother','sir','post','master','kin','bare','other'},'calendar':{'minguo','gregorian','telegraphic','ganzhi','lunar','unstated'},'precision':{'day','month','year','month-day','undated'},'yearBasis':{'printed','printed-2digit','toc','attachment-heading','inferred'},
      'class':{'attendant','view','seat'},'by':{'human','rule','image'},'position':{'body','signed','head','after-dateline','after-signed','margin'}}
def nos(s): return re.sub(r'\s','',s)
def u16slice(t,a,b):
    # 偏移以 UTF-16 碼元計（與 README 的 ann 同）；Python 字串以碼位計，故先轉碼
    e=t.encode('utf-16-le'); return e[2*a:2*b].decode('utf-16-le','surrogatepass')
def text_of(d,field,p): return d['body'][p]['t'] if field=='body' else d['editorNotes'][p]['text']
def ulen(t): return len(t.encode('utf-16-le'))//2
def pos_ok(d,field,pt):
    n=len(d['body']) if field=='body' else len(d['editorNotes'])
    return 0<=pt[0]<n and 0<=pt[1]<=ulen(text_of(d,field,pt[0]))
def slice_chars(d,s,e):
    out=[]
    for p in range(s[0],e[0]+1):
        t=d['body'][p]['t']; a=s[1] if p==s[0] else 0; b=e[1] if p==e[0] else ulen(t)
        out+=[c for c in u16slice(t,a,b) if not c.isspace()]
    return out
def amount(c):
    t=c['sic'] if isinstance(c,dict) and 'sic' in c else (c['text'] if isinstance(c,dict) else c)
    t=re.sub(r'^[^\d]*','',t).replace('元','').rstrip('-')
    return int(t.replace(',','')) if re.fullmatch(r'\d{1,3}(,\d{3})+|\d+',t) else None
def check(path):
    d=json.load(open(path)); err=[]; mk=d['markup']; sp=mk['spans']; ids={}
    for s in sp:
        t=s['type']; f=s.get('field','body')
        if t not in TYPES: err.append('%s 未登記型別'%t); continue
        if s['id'] in ids: err.append('id 重複 '+s['id'])
        ids[s['id']]=s
        for k in REQ.get(t,[]):
            if k not in s: err.append('%s %s 缺 %s'%(s['id'],t,k))
        if not ('signer' in s or 'signers' in s) and t=='signed': err.append(s['id']+' signed 缺 signer')
        for k,v in ENUM.items():
            if k in s and s[k] not in v: err.append('%s %s=%r 不在列舉'%(s['id'],k,s[k]))
        for (tt,k),v in TYPE_ENUM.items():
            if t==tt and k in s and s[k] not in v: err.append('%s %s=%r 不在列舉'%(s['id'],k,s[k]))
        a,b=s['start'],s['end']
        if not(pos_ok(d,f,a) and pos_ok(d,f,b)) or tuple(a)>tuple(b): err.append(s['id']+' 範圍越界'); continue
        if 'q' in s:
            if a[0]!=b[0] or u16slice(text_of(d,f,a[0]),a[1],b[1])!=s['q']: err.append('%s q 與切片不符'%s['id'])
    refs={a['note'] for p in d['body'] for a in p.get('ann',[]) if a['type']=='noteRef'}
    for s in sp:
        an=s.get('anchor')
        if an and an.get('noteRef') not in refs: err.append('%s anchor.noteRef=%s 在正文無此註號'%(s['id'],an.get('noteRef')))
    # 巢狀：同欄任兩段不得部分重疊
    for f in ('body','editorNotes'):
        L=[s for s in sp if s.get('field','body')==f and s['type'] in TYPES]
        for i,x in enumerate(L):
            for y in L[i+1:]:
                xs,xe,ys,ye=map(tuple,(x['start'],x['end'],y['start'],y['end']))
                if xe<=ys or ye<=xs: continue
                if (xs<=ys and ye<=xe) or (ys<=xs and xe<=ye): continue
                err.append('部分重疊 %s(%s) × %s(%s)'%(x['id'],x['type'],y['id'],y['type']))
    for s in sp:
        for k in ('replyTo','target'):
            v=s.get(k)
            if v and v!='letter' and v not in ids: err.append('%s.%s=%s 無此 id'%(s['id'],k,v))
    # 覆蓋與缺席
    parts=[('%s'%d['sample'],None)]+[(s['attId'],s) for s in sp if s['type']=='attachment' and s.get('own')]
    def inside(x,part):
        if part is None:
            return not any(a['type']=='attachment' and tuple(a['start'])<=tuple(x['start'])<tuple(a['end']) for a in sp if a.get('field','body')=='body') or x.get('field','body')!='body'
        return x.get('field','body')=='body' and tuple(part['start'])<=tuple(x['start'])<tuple(part['end'])
    for scope,part in parts:
        for t in ('appellation','ticheng','wish','closingFormula','signed','dateline'):
            have=[x for x in sp if x['type']==t and (inside(x,part) or (t=='endorsement'))]
            gone=any(a['scope']==scope and a['type']==t for a in mk['absent'])
            if have and gone: err.append('%s %s 同時標有與標缺席'%(scope,t))
            if not have and not gone and 'struct' in mk['coverage']: err.append('%s 未標 %s 亦未登記缺席'%(scope,t))
    # 表格
    tspans={s['id']:s for s in sp if s['type']=='table'}
    for tb in mk.get('tables',[]):
        if tb['id'] not in tspans: err.append('表 %s 無對應 span'%tb['id']); continue
        w=len(tb['cols'])
        for r in tb['rows']:
            if len(r['cells'])!=w: err.append('%s %s 列寬 %d≠%d'%(tb['id'],r['id'],len(r['cells']),w))
        # rowspan 與 null 對帳
        for ci in range(w):
            pend=0
            for r in tb['rows']:
                c=r['cells'][ci]
                if pend>0:
                    if c is not None: err.append('%s %s 欄%d 應為 null（被上列 rowspan 蓋住）'%(tb['id'],r['id'],ci))
                    pend-=1
                else:
                    if c is None and tb['cols'][ci].get('outside') is None and r['role']!='body': pass
                    if isinstance(c,dict) and c.get('rowspan',1)>1: pend=c['rowspan']-1
            if pend>0: err.append('%s 欄%d rowspan 超出表尾'%(tb['id'],ci))
        rid=[r['id'] for r in tb['rows']]
        for b in tb.get('pageBreaks',[]):
            if b['beforeRow'] not in rid: err.append('%s pageBreaks.beforeRow=%s 不存在'%(tb['id'],b['beforeRow']))
        brk=[rid.index(b['beforeRow']) for b in tb.get('pageBreaks',[]) if b['beforeRow'] in rid]
        for ci in range(w):
            for ri,r in enumerate(tb['rows']):
                c=r['cells'][ci]
                if isinstance(c,dict) and c.get('rowspan',1)>1:
                    cross=any(ri<x<ri+c['rowspan'] for x in brk)
                    if cross!=bool(c.get('crossesBreak')): err.append('%s %s 欄%d crossesBreak 應為 %s'%(tb['id'],r['id'],ci,cross))
        keys=[c['key'] for c in tb['cols']]
        tot=[r for r in tb['rows'] if r['role']=='total']
        for i,c in enumerate(tb['cols']):
            if c['kind']!='amount' or not tot: continue
            vals=[amount(r['cells'][i]) for r in tb['rows'] if r['role']=='body']
            if None in vals: err.append('%s %s 欄有無法解析之金額'%(tb['id'],c['key'])); continue
            tv=amount(tot[0]['cells'][i])
            if sum(vals)!=tv: err.append('%s %s 欄加總 %d≠合計 %s'%(tb['id'],c['key'],sum(vals),tv))
        if {'monthly','allow','total'}<=set(keys):
            for r in tb['rows']:
                if r['role']=='body':
                    m,a,t=(amount(r['cells'][keys.index(k)]) for k in ('monthly','allow','total'))
                    if None not in (m,a,t) and m+a!=t: err.append('%s %s 橫向 %d+%d≠%d'%(tb['id'],r['id'],m,a,t))
        # src 對文字層
        def unit(src,txt,name):
            if not src: return
            if Counter(slice_chars(d,*src))!=Counter(nos(txt)): err.append('%s %s src 切片與單位文字不符'%(tb['id'],name))
        if tb.get('title'): unit(tb['title'].get('src'),tb['title']['text'],'title')
        hdr=''.join(c for c in tb['header']['cells'] if isinstance(c,str)) if tb.get('header') else ''
        if tb.get('header'): unit(tb['header'].get('src'),hdr,'header')
        for r in tb['rows']:
            txt=''.join((c['text'] if isinstance(c,dict) else c) for c in r['cells'] if c is not None and not (isinstance(c,dict) and c.get('inText') is False))
            unit(r.get('src'),txt,r['id'])
        for b in tb.get('pageBreaks',[]):
            if tb['title']: unit(b['src'][0],tb['title']['text'],'repeat-title')
            unit(b['src'][1],hdr,'repeat-header')
    return err
if __name__=='__main__':
    fs=sys.argv[1:] or sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)),'*.json')))
    bad=0
    for f in fs:
        e=check(f); print(os.path.basename(f),'OK' if not e else '%d 項'%len(e))
        for x in e[:30]: print('  ',x)
        bad+=bool(e)
    sys.exit(1 if bad else 0)
