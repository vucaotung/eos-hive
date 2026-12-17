import json,collections
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment
res=json.load(open('/tmp/dm/work/extra.json'))['res']
mats=json.load(open('mat_prices.json')); eqs=json.load(open('eq_prices.json'))
def nk(n): return 'name:'+' '.join(n.split()).lower()
LAB={'nhân công nhóm 1':(409000,358000,'I.1'),'nhân công nhóm 2':(428000,372000,'I.2'),'nhân công nhóm 3':(443000,386000,'I.3'),
     'nhân công nhóm 4':(470000,409000,'I.4'),'kỹ sư':(451000,419000,'III.1'),'kỹ sư 4,0/8':(451000,419000,'III.1'),'kỹ sư 5,0/8':(451000,419000,'III.1'),'thợ lặn':(790000,729000,'III.2')}
MAN={('Xi măng','kg'):(1350,'Chọn xi măng PCB30 bao (Thành Thắng/Hoàng Long) 1.350.000 đ/tấn, CBG tr.6-7: loại phổ biến cho vữa xây trát, giá ở giữa dải PCB30'),
     ('Thép tròn','kg'):(15300,'Thép Việt Ý CB300V D12, CBG tr.9 (dải 15.200-16.000)'),
     ('Gạch viên','viên'):(1900,'Gạch chỉ 6,5x10,5x22cm, CBG tr.365'),
     ('Que hàn','kg'):(25000,'Que hàn, CBG tr.348/361/380'),
     ('Ô xy','chai'):(57000,'Oxy chai, CBG tr.361'),
     ('Điện năng','kwh'):(1987,'Giá điện trong QĐ 2075 (chưa VAT)'),
     ('Xăng','kg'):(34359,'Xăng E10 RON95 24.910 đ/lít (QĐ 2075) quy đổi 0,725 kg/lít'),
     ('Dầu diezel','lít'):(29250,'Diezel 0,05S 29.250 đ/lít (QĐ 2075)'),
     ('Dầu diezel','kg'):(34824,'Diezel 29.250 đ/lít quy đổi 0,84 kg/lít')}
items=[];seen=set();lab=[];matrows=[];eqrows=[]
def add(name,unit,price,typ,src,conf):
    k=nk(name)
    if k in seen: return
    seen.add(k); items.append({'resource_key':k,'unit_price':str(price),'currency':'VND','resource_name':name,'resource_type':typ,'unit':unit})
for r in res:
    if r['type']!='labor': continue
    k=' '.join(r['name'].split()).lower()
    if k in LAB:
        v1,v2,g=LAB[k]
        if r['unit']=='giờ': v1,v2=round(v1/8),round(v2/8)
        lab.append([r['name'],r['unit'],r['n'],g,v1,v2,'QĐ 2036/QĐ-SXD']); add(r['name'],r['unit'],v1,'labor','',1)
    else: lab.append([r['name'],r['unit'],r['n'],'','','','chưa gán: tên/đơn vị lệch do tách bảng'])
for m in sorted(mats,key=lambda m:-m['n']):
    key=(m['name'],m['unit'])
    if key in MAN:
        p,note=MAN[key]; matrows.append([m['name'],m['unit'],m['n'],p,'chọn tay',note]); add(m['name'],m['unit'],p,'material','',1)
    elif m['conf'] in ('cao','trung bình') and m.get('price'):
        matrows.append([m['name'],m['unit'],m['n'],m['price'],m['conf'],m['ex']]); add(m['name'],m['unit'],m['price'],'material','',1)
    else:
        matrows.append([m['name'],m['unit'],m['n'],m.get('price'),m['conf']+' (chưa nạp)',m['ex']])
for e in sorted(eqs,key=lambda e:-e['n']):
    if e['conf'] in ('cao','trung bình') and e.get('price'):
        eqrows.append([e['name'],e['unit'],e['n'],e['price'],e['price2'],e['conf'],e['ex']]); add(e['name'],e['unit'],e['price'],'equipment','',1)
    else: eqrows.append([e['name'],e['unit'],e['n'],e['price'],e['price2'],e['conf']+' (chưa nạp)',e['ex']])
json.dump({'items':items},open('/mnt/project-files/dinh-muc/bang-gia-HN-2026Q3-erp-bulk.json','w'),ensure_ascii=False)
c=collections.Counter(i['resource_type'] for i in items); print(len(items),c)
def share(rows,col):
    t=sum(r[2] for r in rows); h=sum(r[2] for r in rows if str(r[col]).startswith(('cao','trung','chọn','QĐ'))); return h/t
print('mat usage',share(matrows,4),'eq usage',share(eqrows,5),'lab',share(lab,6))
wb=Workbook(); H=Font(bold=True,color='FFFFFF'); F=PatternFill('solid',fgColor='1F4E78')
def sheet(ws,hdr,rows,widths):
    ws.append(hdr)
    for x in ws[1]: x.font=H; x.fill=F; x.alignment=Alignment(wrap_text=True)
    for r in rows: ws.append(r)
    for i,w in enumerate(widths): ws.column_dimensions[chr(65+i)].width=w
    ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
ws=wb.active; ws.title='Tong hop'
for l in ['Bảng giá tài nguyên Hà Nội cho định mức TT 38/2026 (vùng ERP VN_TT38_2026) — Vùng I, chưa VAT',
          'Nhân công: QĐ 2036/QĐ-SXD. Ca máy: QĐ 2075 giá ca máy Hà Nội 2026 (thay QĐ 2037). Vật liệu: CBG VLXD Hà Nội quý III/2026 số 03.02/2026/CBGVL-SXD.',
          f'Sẽ nạp {len(items)} dòng: nhân công {c["labor"]}, vật liệu {c["material"]}, ca máy {c["equipment"]}. Dòng "(chưa nạp)" là giá ghép chưa chắc, cần người chọn.']: ws.append([l])
ws['A1'].font=Font(bold=True,size=14); ws.column_dimensions['A'].width=150
sheet(wb.create_sheet('Nhan cong'),['Tài nguyên','Đơn vị','Số công tác','Nhóm QĐ 2036','Vùng I','Vùng II','Nguồn'],sorted(lab,key=lambda r:-r[2]),[30,10,12,14,12,12,40])
sheet(wb.create_sheet('Vat lieu'),['Tài nguyên','Đơn vị','Số công tác','Giá (VND)','Độ tin cậy','Căn cứ / mục khớp'],matrows,[40,8,12,14,22,110])
sheet(wb.create_sheet('Ca may'),['Máy thi công','Đơn vị','Số công tác','Vùng I (VND/ca)','Vùng II','Độ tin cậy','Mục khớp QĐ 2075'],eqrows,[40,8,12,16,14,22,110])
wb.save('/mnt/project-files/dinh-muc/bang-gia-HN-2026Q3-de-xuat.xlsx')
