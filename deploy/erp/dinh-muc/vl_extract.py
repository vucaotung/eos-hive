import pdfplumber,json,re,sys
f="/mnt/user-data/uploads/b470230a-C_ng_b__gi__VLXD_H__N_i_Qu__III.2026_dutoanf1.com.pdf___version_1"
UNITS=re.compile(r'^(m|m2|m3|m²|m³|kg|tấn|tấn|cái|bộ|viên|lít|l|cây|thanh|tấm|cuộn|bao|hộp|chiếc|md|m dài|kg|gam|mg|lọ|chai|thùng|hũ|can|ống|tuýp|bình|đôi|cặp|mét|km|ha|tờ|quả|con|khối|tạ|gói|túi|set|module|modul|kit|phôi|hòn|đĩa)$',re.I)
def clean(s): return ' '.join((s or '').split())
def price(s):
    s=(s or '').replace(' ','')
    m=re.search(r'(\d[\d,\.]*)$',s)
    if not m: return None
    v=m.group(1)
    if re.match(r'^\d{1,3}([,\.]\d{3})+$',v): return int(re.sub(r'[,\.]','',v))
    if re.match(r'^\d+$',v): return int(v)
    return None
out=[];company=None;section=None
with pdfplumber.open(f) as pdf:
    for pn,p in enumerate(pdf.pages):
        for t in p.extract_tables():
            for r in t:
                c=[clean(x) for x in r]
                if not any(c): continue
                if any('Tên vật liệu' in x or 'Danh mục giá' in x for x in c): continue
                pr=price(c[-1])
                nonempty=[x for x in c if x]
                if pr is None:
                    # company / section row
                    if len(nonempty)<=2:
                        txt=nonempty[-1]
                        if re.search(r'(?i)công ty|tổng công ty|hợp tác xã|chi nhánh|nhà máy',txt): company=txt
                        else: section=txt
                    continue
                unit=next((x for x in c[1:-1] if UNITS.match(x)),'')
                if len(c)>=10:
                    name=c[2] if not UNITS.match(c[2]) else c[1]
                    grp=c[1]
                    maker=next((x for x in c[5:9] if re.search(r'(?i)công ty|tập đoàn|corp|ltd|sdn|co\.',x)),company or '')
                else:
                    cand=[x for x in c[:-1] if x and not UNITS.match(x) and not re.match(r'^\d+$',x)]
                    name=cand[-1] if cand else ''
                    grp=section or ''; maker=company or section or ''
                if not name: continue
                out.append({'page':pn+1,'group':grp,'name':name,'unit':unit,'price':pr,'maker':maker,'section':section,'cols':len(c)})
        if pn%50==0: print(pn,len(out),file=sys.stderr)
json.dump(out,open('vl_items.json','w'),ensure_ascii=False)
print(len(out))
