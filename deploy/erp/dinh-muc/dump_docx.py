import docx,json,sys
from docx.table import Table
d=docx.Document('/tmp/dm/conv/Phu luc.docx')
out=[]
def txt(el): return ''.join(x.text or '' for x in el.iter() if x.tag.endswith('}t')).strip()
for el in d.element.body.iterchildren():
    tag=el.tag.split('}')[1]
    if tag=='p':
        t=txt(el)
        if t: out.append({'p':t})
    elif tag=='tbl':
        tb=Table(el,d)
        rows=[]
        for r in tb.rows:
            cells=[]; prev=None
            for c in r.cells:
                if c._tc is prev: cells.append(None); continue  # merged
                prev=c._tc
                cells.append(c.text.strip())
            rows.append(cells)
        out.append({'t':rows})
json.dump(out,open('/tmp/dm/work/linear.json','w'),ensure_ascii=False)
print(len(out))
