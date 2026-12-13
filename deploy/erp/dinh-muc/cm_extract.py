import pdfplumber,json,re
f="/mnt/user-data/uploads/c29f4bb4-Q__2075_gi__ca_m_y_H__N_i_compressed.pdf"
def c(s): return ' '.join((s or '').split())
def n(s):
    s=c(s).replace('.','').replace(' ','')
    return int(s) if s.isdigit() else None
out=[];parent=None
with pdfplumber.open(f) as pdf:
    for p in pdf.pages:
        for t in p.extract_tables():
            for r in t:
                r=[c(x) for x in r]
                if len(r)<15: continue
                code=r[1]
                if not re.match(r'^M\d{3}\.\d{4}$',code): continue
                v1,v2=n(r[-2]),n(r[-1])
                if v1 is None:
                    parent=r[2]; continue
                name=r[2]
                full=(parent.rstrip(':')+' '+name) if parent and code[:-2]==code[:-2] and re.match(r'^[\d,\.≤<>]',name) else name
                out.append({'code':code,'name':full,'short':name,'price1':v1,'price2':v2,'fuel':r[7]+' '+r[8]})
json.dump(out,open('camay.json','w'),ensure_ascii=False)
print(len(out)); 
for x in out[:5]+out[400:405]: print(x)
