import json,re,unicodedata,statistics,collections,sys
items=json.load(open('/mnt/project-files/dinh-muc/dinh-muc-TT38-2026-erp-import.json'))
P=json.load(open('/tmp/chk/deploy/erp/dinh-muc/bang-gia-HN-2026Q3-erp-bulk.json'))
P=P['items'] if isinstance(P,dict) else P
v=json.load(open('/tmp/dm/vl_items.json')); cm=json.load(open('/tmp/dm/camay.json'))
def key(n): return 'name:'+' '.join(n.lower().split())
def fold(s):
    s=unicodedata.normalize('NFD',s.lower()).replace('đ','d')
    s=''.join(ch for ch in s if unicodedata.category(ch)!='Mn')
    return re.sub(r'(\d),(\d)',r'\1.\2',s)
def norm(s):
    s=fold(s); s=re.sub(r'hoac loai tuong tu|loai tuong tu','',s)
    return re.sub(r'[^a-z0-9\.]','',s)
priced={p['resource_key']:p for p in P}
pn=collections.defaultdict(list)
for p in P: pn[(norm(p['resource_name']),fold(p['unit']))].append(p)
use=collections.Counter(); units=collections.defaultdict(collections.Counter); typ={}; ex=collections.defaultdict(list)
for it in items:
    for c in it['components']:
        k=key(c['name'])
        if k in priced: continue
        use[c['name']]+=1; units[c['name']][c['unit']]+=1; typ[c['name']]=c.get('type')
        if len(ex[c['name']])<3: ex[c['name']].append(it['code'])
STOP={'loai','cac','va','cho','bang','co','the','hoac','tuong','tu'}
UN={'kg':'kg','tan':'tan','m':'m','md':'m','m2':'m2','m3':'m3','cai':'cai','chiec':'cai','bo':'bo','vien':'vien','lit':'lit','l':'lit','tam':'tam','thanh':'thanh','cay':'cay','cuon':'cuon','chai':'chai','binh':'chai','hop':'hop'}
def un(u): f=fold(u).strip(); return UN.get(f,f)
def toks(s): return [t.strip('.') for t in re.sub(r'[^a-z0-9\.]+',' ',fold(re.sub(r'\(.*?\)','',s))).split() if t.strip('.') and t.strip('.') not in STOP]
VI=[(set(toks(x['name'])),un(x['unit']),x) for x in v]
def mat(name,unit):
    rt=toks(name); ru=un(unit)
    if not rt: return None
    need=len(rt) if len(rt)<3 else len(rt)-1
    out=[]
    for t,u,x in VI:
        if rt[0] not in t: continue
        if sum(k in t for k in rt)<need: continue
        p=x['price']
        if u==ru: out.append((p,x))
        elif ru=='kg' and u=='tan': out.append((p/1000,x))
        elif ru=='tan' and u=='kg': out.append((p*1000,x))
    if not out: return None
    ps=sorted(p for p,_ in out)
    if ps[-1]/max(ps[0],1)>5: return None
    return round(statistics.median(ps)),'; '.join(f"{x['name'][:45]} ({x['unit']}) {x['price']:,}" for _,x in out[:2])+f' [CBG trang {out[0][1]["page"]}]'
EQU={'l','lit','kw','cv','t','tan','m3','m','kg','h','mm','kva','v','kv','tm','w','hp','m2','phi'}
def ep(s):
    s=fold(s).replace('can cau','can truc')
    nums=set(float(x) for x in re.findall(r'\d+(?:\.\d+)?',s))
    return [w for w in re.findall(r'[a-z]+',s) if w not in EQU and w not in STOP],nums
CM=[(set(ep(x['name'])[0]),ep(x['name'])[1],x) for x in cm]
def eq(name):
    w,n=ep(name)
    if not w: return None
    for mode in ('words+nums','words'):
        c=[x for ws,ns,x in CM if all(k in ws for k in w) and (n<=ns if mode=='words+nums' else True)]
        if c and mode=='words' and n:  # nearest size
            def dist(x): 
                xs=ep(x['name'])[1]; return min((abs(a-b)/max(b,1) for a in xs for b in n),default=9)
            c=sorted(c,key=dist)[:2]
        if c:
            ps=sorted(x['price1'] for x in c)
            if ps[-1]/max(ps[0],1)>3: continue
            return round(statistics.median(ps)),'; '.join(f"{x['code']} {x['name'][:55]} {x['price1']:,}" for x in c[:2])+' [QĐ 2075]'
    return None
PCT={'Vật liệu khác','Máy khác','Vật liệu phụ','Nhân công khác'}
rows=[]
for name,n in use.most_common():
    u=units[name].most_common(1)[0][0]; t=typ[name]
    r={'name':name,'unit':u,'units':dict(units[name]),'type':t,'uses':n,'examples':', '.join(ex[name])}
    if name in PCT or u=='%' or name=='Hao phí' or not u:
        r.update(kind='bo qua (% hoac dong loi)'); rows.append(r); continue
    al=pn.get((norm(name),fold(u)))
    if al: r.update(kind='dong nghia',price=float(al[0]['unit_price']),src='Trùng tên đã có giá: '+al[0]['resource_name']); rows.append(r); continue
    m=eq(name) if t=='equipment' and fold(u)=='ca' else mat(name,u)
    if m: r.update(kind='khop thap',price=m[0],src=m[1])
    else: r.update(kind='can bao gia')
    rows.append(r)
c=collections.Counter(r['kind'] for r in rows); print(c)
print({k:sum(r['uses'] for r in rows if r['kind']==k) for k in c})
json.dump(rows,open('/tmp/dm/f3/fill3.json','w'),ensure_ascii=False,indent=0)
for r in rows:
    if r['kind'] in('dong nghia','khop thap'): print(r['uses'],r['name'][:40],r['unit'],r['price'],'|',r['src'][:110])
