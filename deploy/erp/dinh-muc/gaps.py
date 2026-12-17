import json,collections
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
items=json.load(open('/tmp/dm/work/erp_import.json'))
bulk=json.load(open('/mnt/project-files/dinh-muc/bang-gia-HN-2026Q3-erp-bulk.json'))['items']
priced={b['resource_key'] for b in bulk}
mats={m['name']:m for m in json.load(open('mat_prices.json'))}
eqs={m['name']:m for m in json.load(open('eq_prices.json'))}
def nk(n): return 'name:'+' '.join(n.split()).lower()
full=[];part=[];none=[]
res=collections.OrderedDict()
TY={'material':'Vật liệu','labor':'Nhân công','equipment':'Máy thi công','other':'Khác'}
for o in items:
    comps=[c for c in o['components'] if c['unit']!='%']
    miss=[c for c in comps if nk(c['name']) not in priced]
    for c in miss:
        r=res.setdefault(nk(c['name']),{'name':c['name'],'unit':c['unit'],'type':c['type'],'items':0,'codes':[],'units':collections.Counter()})
        if c['unit']: r['units'][c['unit']]+=1
        r['items']+=1
        if len(r['codes'])<5: r['codes'].append(o['code'])
    row=[o['code'],o['description'],o['unit'],o['classification']['phu_luc'],len(comps),len(miss),'; '.join(f"{c['name']} ({c['unit']})" for c in miss)]
    if not miss: full.append(row)
    elif len(miss)<len(comps): part.append(row)
    else: none.append(row)
print(len(full),len(part),len(none),len(res))
R=sorted(res.values(),key=lambda r:-r['items'])
cum=0;tot=sum(r['items'] for r in R);top=None
for i,r in enumerate(R):
    cum+=r['items']
    if top is None and cum/tot>=0.8: top=i+1
print('resources for 80% of gaps',top)
# how many items become full if top-N priced
def gain(n):
    keys={nk(r['name']) for r in R[:n]}
    return sum(1 for row in part+none if all(nk(x.rsplit(' (',1)[0]) in keys for x in row[6].split('; ')))
for n in (50,100,200): print(n,gain(n))
wb=Workbook(); H=Font(bold=True,color='FFFFFF'); F=PatternFill('solid',fgColor='1F4E78'); Y=PatternFill('solid',fgColor='FFF2CC')
def sheet(ws,hdr,rows,widths,fillcols=()):
    ws.append(hdr)
    for x in ws[1]: x.font=H; x.fill=F; x.alignment=Alignment(wrap_text=True,vertical='center')
    for r in rows: ws.append(r)
    for i,w in enumerate(widths): ws.column_dimensions[chr(65+i)].width=w
    for col in fillcols:
        for cell in ws[col][1:]: cell.fill=Y
    ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
ws=wb.active; ws.title='Huong dan'
for l in ['TÀI NGUYÊN CÒN THIẾU GIÁ — định mức TT 38/2026, vùng ERP VN_TT38_2026 (Hà Nội, Vùng I, chưa VAT)',
          f'Tình trạng: {len(full)} công tác đủ giá, {len(part)} thiếu một phần, {len(none)} chưa có giá. {len(R)} tài nguyên cần bổ sung giá.',
          f'Ưu tiên: {top} tài nguyên đầu bảng chiếm 80% số lượt thiếu.',
          'Cách điền: sheet "1-Tai nguyen can gia", điền cột F (Đơn giá) và G (Nguồn). Giữ nguyên cột A-B (tên, đơn vị) vì ERP khớp theo tên.',
          'Nguồn ưu tiên: CBG VLXD Hà Nội quý III/2026 → báo giá nhà cung cấp → giá công trình tương tự. Ghi rõ số trang/số báo giá.',
          'Ô "Gợi ý" là giá máy ghép được nhưng độ tin cậy thấp — chỉ dùng khi đã kiểm tra.',
          'Một tên có nhiều đơn vị (cột B có CẢNH BÁO): ERP chỉ giữ 1 giá cho 1 tên, điền giá theo đơn vị chính và ghi chú để xử lý riêng.',
          'Sheet 2 và 3 để tra công tác nào bị ảnh hưởng; không cần điền.']: ws.append([l])
ws['A1'].font=Font(bold=True,size=13); ws.column_dimensions['A'].width=130
rows=[]
for i,r in enumerate(R,1):
    hint=''
    m=mats.get(r['name']) or eqs.get(r['name'])
    if m and m.get('price'): hint=f"{m['price']:,} ({m['conf']}): {m['ex'][:120]}"
    rows.append([r['name'],(r['units'].most_common(1)[0][0] if r['units'] else '') + (' (CẢNH BÁO: còn dùng ' + ', '.join(u for u in r['units'] if u!=r['units'].most_common(1)[0][0]) + ')' if len(r['units'])>1 else ''),TY.get(r['type'],r['type']),r['items'],', '.join(r['codes']),None,None,hint,i])
sheet(wb.create_sheet('1-Tai nguyen can gia'),['Tên tài nguyên','Đơn vị','Loại','Số công tác thiếu','Ví dụ mã','Đơn giá (VND) - ĐIỀN','Nguồn giá - ĐIỀN','Gợi ý (độ tin cậy thấp)','Thứ tự ưu tiên'],rows,[40,22,13,14,40,18,30,70,10],fillcols=('F','G'))
sheet(wb.create_sheet('2-Cong tac thieu mot phan'),['Mã hiệu','Tên công tác','Đơn vị','Phụ lục','Số hao phí','Số thiếu giá','Tài nguyên thiếu giá'],sorted(part,key=lambda r:r[0]),[12,80,10,8,10,10,90])
sheet(wb.create_sheet('3-Cong tac chua co gia'),['Mã hiệu','Tên công tác','Đơn vị','Phụ lục','Số hao phí','Số thiếu giá','Tài nguyên thiếu giá'],sorted(none,key=lambda r:r[0]),[12,80,10,8,10,10,90])
wb.save('/mnt/project-files/dinh-muc/bo-sung-gia-con-thieu.xlsx')
print(collections.Counter(r['type'] for r in R))
for r in R[:25]: print(r['items'],r['name'],r['unit'],r['type'])
