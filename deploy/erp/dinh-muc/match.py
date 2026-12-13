import json,re,unicodedata,statistics,collections
v=json.load(open('vl_items.json'))
res=json.load(open('/tmp/dm/work/extra.json'))['res']
def fold(s):
    s=unicodedata.normalize('NFD',s.lower()).replace('đ','d')
    s=''.join(ch for ch in s if unicodedata.category(ch)!='Mn')
    s=re.sub(r'(\d),(\d)',r'\1.\2',s)
    return s
def toks(s):
    s=fold(s); s=re.sub(r'[^a-z0-9\.]+',' ',s)
    return [t.strip('.') for t in s.split() if t.strip('.')]
U={'kg':'kg','tan':'tan','m':'m','met':'m','md':'m','m dai':'m','m2':'m2','m²':'m2','m3':'m3','m³':'m3','cai':'cai','chiec':'cai','bo':'bo','vien':'vien','lit':'lit','l':'lit','tam':'tam','thanh':'thanh','cay':'cay','cuon':'cuon'}
def un(u): return U.get(fold(u).strip(),fold(u).strip())
idx=[]
for x in v:
    t=set(toks(x['name'])); idx.append((t,un(x['unit']),x))
def cands(r):
    rt=toks(r['name']); ru=un(r['unit'])
    if not rt: return []
    out=[]
    for t,u,x in idx:
        if all(k in t for k in rt):
            p=x['price']
            if u==ru: out.append((p,x))
            elif ru=='kg' and u=='tan': out.append((p/1000,x))
            elif ru=='tan' and u=='kg': out.append((p*1000,x))
    return out
rows=[]
for r in res:
    if r['type'] not in ('material','other') or r['unit'] in ('%','') or r['name']=='Hao phí': continue
    c=cands(r)
    if c:
        ps=sorted(p for p,_ in c)
        med=statistics.median(ps)
        spread=(ps[-1]/ps[0]) if ps[0] else 99
        conf='cao' if len(ps)>=2 and spread<=2 else ('trung bình' if len(ps)>=1 and spread<=4 else 'thấp')
        rows.append({**r,'n_cand':len(ps),'price':round(med),'min':round(ps[0]),'max':round(ps[-1]),'conf':conf,'ex':'; '.join(f"{x['name'][:50]} ({x['unit']}) {x['price']:,}" for _,x in c[:3]),'page':c[0][1]['page']})
    else: rows.append({**r,'n_cand':0,'price':None,'conf':'không có','ex':''})
mats=[r for r in rows]
tot=len(mats); hit=[r for r in mats if r['n_cand']]
use=sum(r['n'] for r in mats); usehit=sum(r['n'] for r in hit)
print('materials',tot,'matched',len(hit),f'usage coverage {usehit/use:.0%}')
print(collections.Counter(r['conf'] for r in mats))
for r in sorted(mats,key=lambda r:-r['n'])[:40]: print(r['n'],r['name'][:35],r['unit'],r['n_cand'],r['price'],r['conf'],r['ex'][:90])
json.dump(rows,open('mat_prices.json','w'),ensure_ascii=False)
