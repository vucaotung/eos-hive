import json,re,collections,unicodedata
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
it=json.load(open('items.json')); issues=json.load(open('issues.json'))
PL={'I':'Định mức dự toán khảo sát xây dựng công trình','II':'Định mức dự toán xây dựng công trình','III':'Định mức dự toán lắp đặt hệ thống kỹ thuật của công trình','IV':'Định mức dự toán lắp đặt máy và thiết bị công nghệ','V':'Định mức dự toán thí nghiệm chuyên ngành xây dựng','VI':'Định mức dự toán sửa chữa và bảo dưỡng công trình xây dựng'}
REGION='VN_TT38_2026'
def sent(s):
    if not s: return s
    letters=[c for c in s if c.isalpha()]
    up=sum(c.isupper() for c in letters)
    if letters and up/len(letters)>0.7:
        s=s.lower(); s=s[0].upper()+s[1:]
        s=re.sub(r'\b(aac|hdpe|pvc|ppr|cv|kw|kv|ii|iii|iv|vi|vii|bê tông cốt thép)\b',lambda m:m.group(1).upper() if m.group(1) not in ('kw','cv','bê tông cốt thép') else {'kw':'kW','cv':'CV'}.get(m.group(1),m.group(1)),s)
    return s
def key(s): return re.sub(r'\W','',s.lower())
def unit_norm(u):
    u=(u or '').strip().rstrip('.')
    m=re.match(r'^1\s*(m|m2|m3|m²|m³|tấn|kg|cái|bộ|cây|bụi|điểm|mẫu|km|ha)\b(.*)$',u)
    if m and not m.group(2).strip(): return m.group(1)
    return u
review=[]; out=[]; seen=collections.Counter()
for x in it:
    comps=[];notes=[]
    for c in x['comps']:
        q=c['quantity']
        if isinstance(q,list):
            v=q[1]
            if re.match(r'^[A-Za-zÀ-ỹđĐ]+$',v): notes.append(f"{c['name']}: {v}")
            else: review.append((x['code'],'giá trị không đọc được',f"{c['name']} = {v!r}"))
            continue
        comps.append({'name':c['name'],'code':'','unit':c['unit'],'quantity':q,'type':c['type']})
    head=sent(x['heading']); work=x['work']
    parts=[head] if head else []
    if work and key(work)!=key(head) and not key(head).startswith(key(work)) and not key(work).startswith(key(head)): parts.append(work)
    elif work and key(work).startswith(key(head)) and len(work)>len(head): parts=[work]
    parts+= [e for e in x['extra']]
    parts+= [v for v in x['variant']]
    desc=' - '.join(p for p in parts if p)
    u_full=x['unit'] or ''
    u=unit_norm(u_full)
    if not u: review.append((x['code'],'thiếu đơn vị tính','')); u='-'
    if len(u)>20:
        desc+=f' (đơn vị: {u_full})'; u=re.split(r'\s',u)[0][:20]
    code=x['code']; seen[code]+=1
    if seen[code]>1:
        review.append((code,'trùng mã trong văn bản gốc',f'bản thứ {seen[code]}: {desc[:90]}')); code=f"{code}#{seen[code]}"
    if not comps: review.append((code,'không có hao phí',desc[:90])); continue
    out.append({'code':code,'description':desc,'descriptions':{'vi':desc},'unit':u,'rate':'0','currency':'VND',
      'source':'TT38/2026/TT-BXD','region':REGION,
      'classification':{'dinh_muc_vn':x['code'],'phu_luc':x['appx'],'chuong':x['chap'] or ''},
      'components':comps,
      'tags':['dinh-muc','TT38-2026','phu-luc-'+x['appx'],x['kind']],
      'metadata':{'van_ban':'Thông tư 38/2026/TT-BXD ngày 26/6/2026','phu_luc':x['appx'],'ten_phu_luc':PL[x['appx']],'chuong':x['chap'],
                  'ma_nhom':x['heading_code'],'don_vi_goc':u_full,'loai':x['kind'],'ghi_chu':notes,'chua_gom_TT85':True}})
for i,t,h in issues: review.append((h[0] if h else '', {'explode_fail':'ô nhiều dòng không khớp','nofooter':'bảng thiếu dòng mã hiệu'}.get(t,t), f'bảng #{i}: {h[1] if h else ""}'))
json.dump(out,open('/tmp/dm/work/erp_import.json','w'),ensure_ascii=False)
# resources
res={}
for o in out:
    for c in o['components']:
        k=(' '.join(c['name'].split()).lower(),c['unit'])
        r=res.setdefault(k,{'name':c['name'],'unit':c['unit'],'type':c['type'],'n':0}); r['n']+=1
print('items',len(out),'resources',len(res),'review',len(review))
print(collections.Counter(o['classification']['phu_luc'] for o in out))
print(collections.Counter(o['metadata']['loai'] for o in out))
print(collections.Counter(r['type'] for r in res.values()))
json.dump({'res':list(res.values()),'review':review},open('/tmp/dm/work/extra.json','w'),ensure_ascii=False)
# Excel
wb=Workbook(); H=Font(bold=True,color='FFFFFF'); F=PatternFill('solid',fgColor='1F4E78')
def sheet(ws,hdr,rows,widths):
    ws.append(hdr)
    for c in ws[1]: c.font=H; c.fill=F; c.alignment=Alignment(wrap_text=True,vertical='center')
    for r in rows: ws.append(r)
    for i,w in enumerate(widths): ws.column_dimensions[chr(65+i)].width=w
    ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
ws=wb.active; ws.title='Tong hop'
cnt=collections.Counter(o['classification']['phu_luc'] for o in out)
ws.append(['Bộ dữ liệu định mức chuẩn hoá để nạp OpenConstructionERP']); ws['A1'].font=Font(bold=True,size=14)
ws.append(['Nguồn: Phụ lục Thông tư 38/2026/TT-BXD (26/6/2026). Chưa gồm sửa đổi của TT 85/2026/TT-BXD (hiệu lực 15/01/2027).'])
ws.append(['Vùng dữ liệu ERP (region): '+REGION+' — đơn giá = 0, tính giá bằng bảng giá tài nguyên theo địa phương.'])
ws.append([]); ws.append(['Phụ lục','Tên','Số công tác'])
for k in ['I','II','III','IV','V','VI']: ws.append([k,PL[k],cnt[k]])
ws.append(['','Tổng',len(out)]); ws.column_dimensions['A'].width=10; ws.column_dimensions['B'].width=70; ws.column_dimensions['C'].width=14
sheet(wb.create_sheet('Cong tac'),['Mã hiệu','Tên công tác','Đơn vị','Phụ lục','Chương','Loại','Số hao phí'],
      [[o['code'],o['description'],o['metadata']['don_vi_goc'] or o['unit'],o['classification']['phu_luc'],o['classification']['chuong'],o['metadata']['loai'],len(o['components'])] for o in out],[12,100,16,8,8,10,10])
TY={'material':'Vật liệu','labor':'Nhân công','equipment':'Máy thi công','other':'Khác'}
sheet(wb.create_sheet('Hao phi'),['Mã hiệu','Loại','Thành phần hao phí','Đơn vị','Định mức'],
      [[o['code'],TY.get(c['type'],c['type']),c['name'],c['unit'],c['quantity']] for o in out for c in o['components']],[12,14,50,10,12])
sheet(wb.create_sheet('Tai nguyen'),['Tài nguyên','Đơn vị','Loại','Số công tác dùng','Đơn giá (VND) - cần điền'],
      [[r['name'],r['unit'],TY.get(r['type'],r['type']),r['n'],None] for r in sorted(res.values(),key=lambda r:(r['type'],-r['n']))],[50,10,14,16,22])
sheet(wb.create_sheet('Can soat'),['Mã hiệu','Vấn đề','Chi tiết'],review,[14,30,90])
import os; os.makedirs('/mnt/project-files/dinh-muc',exist_ok=True)
wb.save('/mnt/project-files/dinh-muc/dinh-muc-TT38-2026-chuan-hoa.xlsx')
