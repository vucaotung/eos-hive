import json,openpyxl
from openpyxl.styles import Font
rows=json.load(open('fill3.json'))
REJ={'Bột cao su','Máy nâng thuỷ lực 135 cv','Máy nâng thuỷ lực 135cv','Máy nâng thủy lực 135 cv','Cọc ống bê tông','Gioăng cao su lá 10mm','Ống gió: D50','Ống gió D50','Đệm chống xoáy','Thép góc L','Ống sứ hạ thế','Thép tròn D10mm','Thép hình 100x100','Thép hình 50x50','Nhôm tấm dày 1,5mm','Sơn cách nhiệt','Đầu neo nhựa','Ống luồn dây Φ52','Que hàn TIG','Que hàn Inox','Thép tròn Φ6'}
# nguồn QĐ 2075 / CBG tìm tay
MAN={'Cân kỹ thuật':(6500,'QĐ 2075 M202.0009 Cân điện tử (gần nhất)'),
 'Máy Scaner':(61300,'QĐ 2075 M201.0035 Máy scanner khổ A3'),
 'Máy vẽ Ploter':(85000,'QĐ 2075 M202.0162 Máy vẽ plotter'),
 'Thép tròn D10mm':(15300,'Theo giá Thép tròn đã nạp (Việt Ý CB300V)'),
 'Thép tròn Φ6':(15300,'Theo giá Thép tròn đã nạp (Việt Ý CB300V)'),
 'Ống thép không rỉ':(None,None),
 'Cầu dao':(50000,'CBG HN Q3/2026: Cầu dao điện 3 pha (cái)')}
out=[];rev=[]
for r in rows:
    n=r['name']
    if n in MAN and MAN[n][0]:
        r.update(kind='nguon tim tay',price=MAN[n][0],src=MAN[n][1])
    elif n in REJ and r.get('kind')=='khop thap':
        r.update(kind='can bao gia',price=None,src='Khớp tự động bị loại: '+r.get('src','')[:80])
    if r['kind'] in('dong nghia','khop thap','nguon tim tay'):
        t={'equipment':'equipment','labor':'labor'}.get(r['type'],'material')
        out.append({'resource_key':'name:'+' '.join(n.lower().split()),'unit_price':str(int(round(r['price']))),'currency':'VND','resource_name':n,'resource_type':t,'unit':r['unit']})
    rev.append(r)
print(len(out),sum(r['uses'] for r in rev if r['kind'] in('dong nghia','khop thap','nguon tim tay')))
json.dump(out,open('bo-sung-gia-HN-2026Q3-dot2-erp-bulk.json','w'),ensure_ascii=False,indent=1)
wb=openpyxl.Workbook();ws=wb.active;ws.title='Dot 2'
H=['Tài nguyên','Đơn vị','Các đơn vị trong TT38','Loại','Số lần dùng','Mã ví dụ','Cách lấy giá','Giá (đ)','Nguồn / ghi chú']
ws.append(H)
for c in ws[1]: c.font=Font(bold=True)
K={'dong nghia':'Trùng tên đã có giá','khop thap':'Khớp tự động (độ tin cậy thấp)','nguon tim tay':'Nguồn tra tay','can bao gia':'Cần báo giá','bo qua (% hoac dong loi)':'Dòng % / dòng lỗi (quy đổi riêng)'}
for r in sorted(rev,key=lambda r:(r['kind']!='can bao gia',-r['uses'])):
    ws.append([r['name'],r['unit'],', '.join(f'{k}:{v}' for k,v in r['units'].items()),r['type'],r['uses'],r['examples'],K[r['kind']],r.get('price'),r.get('src','')])
for col,w in zip('ABCDEFGHI',[45,8,18,10,8,24,28,12,70]): ws.column_dimensions[col].width=w
ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
wb.save('bo-sung-gia-dot2-ra-soat.xlsx')
import collections;print(collections.Counter(r['kind'] for r in rev))
