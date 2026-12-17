import json,re,unicodedata,statistics,collections
cm=json.load(open('camay.json'))
res=json.load(open('/tmp/dm/work/extra.json'))['res']
def fold(s):
    s=unicodedata.normalize('NFD',s.lower()).replace('đ','d')
    return ''.join(ch for ch in s if unicodedata.category(ch)!='Mn')
UNIT={'l','lit','kw','cv','t','tan','m3','m','kg','h','m3/h','mm','kva','v','kv','tm','m3/ph','w','hp','m2'}
SYN={'can cau':'can truc','oto':'o to','o to tu do':'o to tu do'}
def parse(s):
    s=fold(s)
    for a,b in SYN.items(): s=s.replace(a,b)
    nums=set(float(x.replace(',','.')) for x in re.findall(r'\d+(?:[,\.]\d+)?',s))
    words=[w for w in re.findall(r'[a-z]+',s) if w not in UNIT]
    return words,nums
CM=[(set(parse(x['name'])[0]),parse(x['name'])[1],x) for x in cm]
rows=[]
for r in res:
    if r['type']!='equipment' or r['unit'] not in ('ca','Ca'): continue
    w,nums=parse(r['name'])
    if not w: continue
    c=[x for ws,ns,x in CM if all(k in ws for k in w) and nums<=ns]
    if c:
        ps=sorted(x['price1'] for x in c); sp=ps[-1]/max(ps[0],1)
        conf='cao' if len(c)==1 or sp<=1.3 else ('trung bình' if sp<=2 else 'thấp')
        rows.append({**r,'price':round(statistics.median(ps)),'price2':round(statistics.median(x['price2'] for x in c)),'n_cand':len(c),'conf':conf,'ex':'; '.join(f"{x['code']} {x['name'][:60]} {x['price1']:,}" for x in c[:3])})
    else: rows.append({**r,'price':None,'price2':None,'n_cand':0,'conf':'không có','ex':''})
tot=sum(r['n'] for r in rows); hit=sum(r['n'] for r in rows if r['conf'] in('cao','trung bình'))
print(len(rows),collections.Counter(r['conf'] for r in rows),f'usage {hit/tot:.0%}')
for r in sorted(rows,key=lambda r:-r['n'])[:40]: print(r['n'],r['name'][:30],r['conf'],r['price'],r['ex'][:110])
json.dump(rows,open('eq_prices.json','w'),ensure_ascii=False)
