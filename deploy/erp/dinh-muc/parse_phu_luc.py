import json,re,collections
L=json.load(open('linear.json'))
HEAD_RE=re.compile(r'^([A-Z]{2}\.\d{5})\s+(.*)$')
PREFIX_RE=re.compile(r'^[A-Z]{1,2}\.?\d{2,4}$')
SUF_RE=re.compile(r'^\d{1,3}$')
PL_RE=re.compile(r'^\(Phụ lục ([IVX]+) kèm theo')
CATS={'vật liệu':'material','máy thi công':'equipment','máy':'equipment','nhân công':'labor','lao động':'labor'}
def norm(s): return ' '.join((s or '').split())
def catof(name):
    n=norm(name).lower().rstrip(':').strip()
    return CATS.get(n)
def num(s):
    s=(s or '').strip().replace(' ','')
    if s in ('','-','–','—','x'): return None
    if re.match(r'^\d{1,3}(\.\d{3})+(,\d+)?$',s): s=s.replace('.','')
    try: return float(s.replace(',','.'))
    except: return ('RAW',s)
def rtype(name,cat,unit=''):
    low=name.lower(); u=(unit or '').lower().strip()
    if cat is None and u=='công': return 'labor'
    if cat is None and u=='ca': return 'equipment'
    if low.startswith(('nhân công','kỹ sư','công nhân','thợ')): return 'labor'
    if low.startswith('máy') and cat!='material': return 'equipment'
    return cat or 'other'
def explode(c,rescol,unitcol,vstart):
    """split multi-line cells into several rows when line counts agree"""
    name=c[rescol] or ''
    if '\n' not in name: return [c]
    nl=[norm(x) for x in name.split('\n') if norm(x)]
    data=[x for x in nl if not catof(x)]
    ul=[norm(x) for x in (c[unitcol] or '').split('\n') if norm(x)] if unitcol is not None else []
    vls=[[norm(x) for x in (v or '').split('\n') if norm(x)] for v in c[vstart:]]
    if all(len(v) in (0,len(data)) for v in vls) and (unitcol is None or len(ul) in (0,len(data))):
        out=[];k=0
        for x in nl:
            r=list(c)
            r[rescol]=x
            if catof(x):
                if unitcol is not None: r[unitcol]=''
                for j in range(vstart,len(r)): r[j]=''
            else:
                if unitcol is not None: r[unitcol]=ul[k] if ul else ''
                for jj,v in enumerate(vls): r[vstart+jj]=v[k] if v else ''
                k+=1
            if out: r[0]=''  # code only on first
            out.append(r)
        return out
    return None
appx=None;chap=None;unit=None;heading=None;preres=None;cpmode=None;crumbs={}
items=[];issues=[];st=collections.Counter()
for idx,x in enumerate(L):
    if 'p' in x:
        p=norm(x['p'])
        m=PL_RE.match(p)
        if m: appx=m.group(1); continue
        if re.match(r'^(CHƯƠNG|Chương) [IVX]+\b',p) and len(p)<90: chap=re.match(r'^(?:CHƯƠNG|Chương) ([IVX]+)',p).group(1); cpmode=None; continue
        if p.upper().startswith('ĐỊNH MỨC CẤP PHỐI'):
            cpmode=p; crumbs={}; heading=('',p); unit=None; continue
        m=HEAD_RE.match(p)
        if m: heading=(m.group(1),norm(m.group(2))); unit=None; preres=None; cpmode=None; continue
        if cpmode:
            m=re.match(r'^(\d+(?:\.\d+)*)\.?\s+(.*)$',p)
            if m and len(p)<160:
                d=m.group(1).count('.')
                crumbs={k:v for k,v in crumbs.items() if k<d}; crumbs[d]=p
                heading=('',cpmode+' - '+' / '.join(crumbs[k] for k in sorted(crumbs)))
                continue
            if p.startswith('- ') and len(p)<80 and not p.startswith('- Định mức'):
                heading=('',heading[1]+' / '+p[2:]) if heading else ('',p)
        m=re.match(r'^Đơn vị tính\s*:?\s*(.+)$',p)
        if m: unit=m.group(1).strip(); continue
        if re.match(r'^(Nhân công|Kỹ sư|Máy )',p) and len(p)<60: preres=p
        continue
    rows=x['t']
    if not rows or not rows[0]: continue
    h0=norm(rows[0][0]).lower()
    if not (h0.startswith('mã') or h0=='hiệu'):
        st['skip_nonnorm']+=1; continue
    if appx in ('VII','VIII'):
        st['skip_appx_'+appx]+=1; continue
    ncol=max(len(r) for r in rows)
    rows=[list(r)+[None]*(ncol-len(r)) for r in rows]
    # locate header rows / footer rows ; footer: col0 empty, numeric suffixes
    ISH=lambda v: norm(v).lower().startswith('mã') or norm(v).lower()=='hiệu'
    hdr=[r for r in rows if ISH(r[0])]
    H=[norm(v) if v else '' for v in hdr[0]]
    rescol=next((j for j,v in enumerate(H) if v.lower().startswith('thành phần')),None)
    unitcol=None
    for j,v in enumerate(H):
        if v in ('Đơn vị','ĐVT','Đơn vị tính'): unitcol=j
    # split into blocks at footer rows
    blocks=[];cur_h=[];cur_b=[]
    for r in rows:
        c0=norm(r[0])
        if ISH(c0):
            if cur_b: blocks.append((cur_h,cur_b,None)); cur_h=[];cur_b=[]
            cur_h.append(r); continue
        vals=[norm(v) for v in r[1:] if v]
        if not c0 and vals and all(SUF_RE.match(v) for v in vals) and (rescol is None or not norm(r[rescol] or '')):
            blocks.append((cur_h,cur_b,r)); cur_h=[];cur_b=[]; continue
        cur_b.append(r)
    if cur_b: blocks.append((cur_h,cur_b,None))
    for bh,bb,ft in blocks:
        if ft is None or not bb:
            st['block_nofooter']+=1; issues.append((idx,'nofooter',heading)); continue
        if not bh: bh=hdr
        sufcols=[(j,norm(ft[j])) for j in range(1,ncol) if ft[j] and SUF_RE.match(norm(ft[j]))]
        vstart=sufcols[0][0]
        # explode multi-line rows
        body=[]
        bad=False
        bb2=[]
        for r in bb:
            cl=[x for x in (r[0] or '').split('\n') if x.strip()]
            if len(cl)>1:
                parts=[[y for y in (v or '').split('\n') if y.strip()] for v in r]
                if all(len(p) in (0,1,len(cl)) for p in parts):
                    for k in range(len(cl)):
                        bb2.append([ (p[k] if len(p)==len(cl) else (p[0] if p else '')) for p in parts])
                    continue
                else:
                    st['codecol_mismatch']+=1; issues.append((idx,'codecol_mismatch',heading))
            bb2.append(r)
        bb=bb2
        for r in bb:
            if rescol is not None:
                e=explode(r,rescol,unitcol,vstart)
                if e is None: bad=True; e=[r]
                body+=e
            else: body.append(r)
        if bad: st['explode_fail']+=1; issues.append((idx,'explode_fail',heading))
        prefixes=[]
        for r in body:
            v=norm(r[0]).replace(' ','')
            if PREFIX_RE.match(v) and v not in prefixes: prefixes.append(v)
        if not prefixes:
            st['no_prefix']+=1; issues.append((idx,'no_prefix',heading)); continue
        segs=[];prev=None
        for j,s in sufcols:
            if prev is None or int(s)<=prev: segs.append([])
            segs[-1].append((j,s)); prev=int(s)
        def labels(j):
            lab=[]
            for hr in bh:
                k=j
                while k>vstart and not hr[k]: k-=1
                v=norm(hr[k]) if hr[k] else ''
                if v and v not in lab and v not in ('Mã hiệu','Thành phần hao phí','Đơn vị'): lab.append(v)
            return lab
        groups=[]  # (prefix, rows, colsubset)
        pass
        if rescol is None and vstart>2:
            last=vstart-1
            for k in range(1,last):
                run=[];first=None
                def flush(run):
                    vals=[norm(body[i][k]) for i in run if norm(body[i][k] or '')]
                    if len(set(vals))==1:
                        for i in run: body[i][k]=vals[0]
                for i,r in enumerate(body):
                    if not PREFIX_RE.match(norm(r[0]).replace(' ','')): continue
                    lv=norm(r[last] or '')
                    if run and lv and lv==first: flush(run); run=[]
                    if not run: first=lv
                    run.append(i)
                if run: flush(run)
        if rescol is None:
            # type B: each row is one item group
            # carry descriptors
            for r in body:
                v=norm(r[0]).replace(' ','')
                if PREFIX_RE.match(v): groups.append((v,[r],sufcols))
                elif groups: groups[-1][1].append(r)
        elif len(prefixes)>1 and len(segs)==len(prefixes):
            for pre,sg in zip(prefixes,segs): groups.append((pre,body,sg))
        elif len(prefixes)==1:
            groups.append((prefixes[0],body,sufcols))
        else:
            g=[];gp=None;names=set()
            for r in body:
                v=norm(r[0]).replace(' ','')
                nm=norm(r[rescol])
                iscat=bool(catof(nm))
                newg=False
                if PREFIX_RE.match(v) and gp and v!=gp: newg=True
                elif (not iscat) and nm and nm in names: newg=True
                if newg and g:
                    groups.append((gp,g,sufcols)); g=[];gp=None;names=set()
                g.append(r)
                if PREFIX_RE.match(v): gp=v
                if not iscat and nm: names.add(nm)
            if g: groups.append((gp,g,sufcols))
            if any(p is None for p,_,_ in groups):
                st['group_noprefix']+=1; issues.append((idx,'group_noprefix',heading)); groups=[gg for gg in groups if gg[0]]
        for pre,grows,cols in groups:
            nm0=''
            if rescol==1: grows_=[]
            else: grows_=grows
            for r in grows:
                if rescol!=1 and norm(r[0]).replace(' ','')==pre and norm(r[1]): nm0=norm(r[1]); break
            if not nm0:
                for r in grows_:
                    if norm(r[1]): nm0=norm(r[1]); break
            for j,s in cols:
                code=pre+s
                comps=[];cat=None;raw=False
                if rescol is None:
                    q=num(grows[0][j])
                    if q is None: continue
                    if isinstance(q,tuple): raw=True
                    u=(unit or '')
                    ru,_,wu=u.partition('/')
                    rn=preres or ({'công':'Nhân công','ca':'Máy thi công'}.get(ru.strip(),'Hao phí'))
                    comps=[{'name':rn,'unit':ru.strip(),'quantity':q,'type':rtype(rn,None,ru)}]
                    desc_extra=[norm(grows[0][k]) for k in range(2,vstart) if grows[0][k] and norm(grows[0][k])]
                    wunit=wu.strip() or u
                else:
                    desc_extra=[]
                    for r in grows:
                        if norm(r[0]).replace(' ','')==pre:
                            desc_extra=[norm(r[k]) for k in range(2,rescol) if r[k] and norm(r[k])]; break
                    for r in grows:
                        nm=norm(r[rescol]); 
                        c=catof(nm)
                        if c: cat=c; continue
                        if not nm: continue
                        q=num(r[j])
                        if q is None: continue
                        if isinstance(q,tuple): raw=True
                        comps.append({'name':nm,'unit':norm(r[unitcol]) if unitcol is not None else '','quantity':q,'type':('material' if cpmode else rtype(nm,cat,norm(r[unitcol]) if unitcol is not None else ''))})
                    wunit=unit or ('1m3' if cpmode else None)
                    for lb in labels(j):
                        mm=re.search(r'ĐVT\s*:?\s*([^/]+(?:/\s*1\s*km)?)',lb)
                        if mm: wunit=norm(mm.group(1))
                if not comps: continue
                items.append({'code':code,'work':nm0,'heading':heading[1] if heading else '','heading_code':heading[0] if heading else '',
                    'variant':labels(j),'kind':'cap_phoi' if cpmode else 'dinh_muc','extra':desc_extra,'unit':wunit,'appx':appx,'chap':chap,'comps':comps,'raw':raw,'src':idx})
print(st, len(items))
print(collections.Counter(i['appx'] for i in items))
print('raw', sum(i['raw'] for i in items))
codes=collections.Counter(i['code'] for i in items); d=[c for c,n in codes.items() if n>1]
print('dup codes',len(d),d[:30])
ic=collections.Counter(t for _,t,_ in issues); print(ic)
json.dump(items,open('items.json','w'),ensure_ascii=False); json.dump(issues,open('issues.json','w'),ensure_ascii=False)
