# cad2ifc — dựng mô hình IFC từ bản vẽ DXF, đo bóc từ IFC

Phép đo do code làm trên hình học CAD, không do AI nhìn ảnh rồi đoán. AI (agent đo bóc) lo phần đọc hồ sơ,
lập **hồ sơ dự án** (bảng ánh xạ layer, tầng, gốc tọa độ) và hỏi kỹ sư; kỹ sư duyệt ảnh chồng nền và báo cáo.

```
DXF (từng tờ) ──dxfgeo──▶ nét, đa giác, chữ (mm, gốc trục 1×A, cắt theo khung)
             ──recognize▶ cột · tường (cặp nét) · dầm (cặp nét + nhãn BxH) · sàn (lưới tim dầm − ô X)
             ──build────▶ quy ước giao nhau (do-boc-loi) ──ifcwrite──▶ IFC4 + Qto + nguồn DXF
             ──qto──────▶ khối lượng (CSV, Markdown) ; overlay/render3d ▶ ảnh duyệt ; compare_ddc ▶ so với OCD
IFC bất kỳ (SketchUp, ETABS, OCD) ──qto──▶ khối lượng
```

## Cài đặt (Z2, Python 3.12 từ python.org)
```powershell
py -3.12 -m venv C:\EOS\venv-cad2ifc
C:\EOS\venv-cad2ifc\Scripts\python.exe -m pip install -r cad2ifc\requirements.txt
```
DWG phải đổi sang DXF trước (AutoCAD trên Z2 hoặc ODA File Converter). ezdxf không đọc DWG.

## Chạy
```powershell
# dựng IFC + ảnh chồng nền + 3D + khối lượng + báo cáo kiểm; --ddc để so với mô hình OCD đã dựng tay
python -m cad2ifc dung cad2ifc\profiles\dai-bai.yaml --ra C:\EOS\work\dai-bai-ifc\cad2ifc --ddc C:\EOS\work\dai-bai-ifc\ddc\dai-bai-tang1.ddc
# đo bóc từ IFC có sẵn
python -m cad2ifc boc C:\duong-dan\mo-hinh.ifc
# đưa IFC vào OCD rồi ERP (luồng PR 23)
ddc open biet-thu-dai-bai.ifc --export ddc:1.7 biet-thu-dai-bai.ddc
```

Kết quả trong thư mục `--ra`: `<ma_du_an>.ifc`, `chong-<tờ>.png` (xanh dương tường, đỏ cột, xanh lá dầm, vàng sàn
trên nền nét xám), `<ma_du_an>-3d.png`, `khoi-luong-chi-tiet.csv` (mỗi cấu kiện một dòng, có GlobalId),
`BAO-CAO.md` (cảnh báo, bảng khối lượng, đối chiếu OCD).

## Hồ sơ dự án (YAML)
Xem `profiles/dai-bai.yaml`. Mỗi bộ hồ sơ mới chỉ cần một tệp như vậy: khung cắt, các tầng và cao độ, danh sách tờ
(tệp, tầng, lấy cấu kiện gì, gốc tọa độ), và quy tắc nhận dạng (layer, bề dày, nhãn, tiết diện mặc định).
Agent đề xuất bảng này từ danh sách layer; kỹ sư duyệt một lần.

## Quy ước giao nhau đã cài (theo do-boc-loi mục 5.1 và 6)
- Cột lấy hết chiều cao tầng; dầm cắt tại mép cột.
- Dầm phương giữ đủ (`phuong_du`, mặc định trục Y) lấy hết; dầm phương kia cắt tại mép dầm đó.
- Dầm đủ tiết diện; sàn lấy phủ bì trừ ô trống, không trừ dầm (phần mềm dự toán tự trừ). Vì vậy trong IFC sàn và dầm
  giao nhau có chủ ý; chạy clash sẽ báo phần này.
- Tường cắt tại mép cột; tường mẹ nối qua ô cửa (khe có nét cửa, ≤ `khe_cua_max`); ô cửa trừ riêng ở giai đoạn sau.
- Với `cat_duoi_dam: true`, đỉnh tường theo từng đoạn dừng ở đáy dầm, đáy sàn phía trên (một tường, mặt đứng có bậc).
- Cột có dấu X trên mặt bằng tầng là cột tầng dưới dừng lại, không dựng tiếp (`bo_dau_x`).
- Tường hai nét gồm trát được đổi về bề dày xây theo `gia_dinh.be_day_xay`; góc và chữ T được nối lại cho khít.
- Cửa có nhãn (ký hiệu, `rộng x cao`, `Bệ … n`) được dựng thành IfcDoor/IfcWindow và trừ khỏi tường chủ.

## Giả định (`gia_dinh`)
Mỗi giá trị chưa có xác nhận của kỹ sư nằm ở một chỗ trong hồ sơ, kèm `nguon` và `trang_thai`. Đổi `gia_tri` rồi chạy
lại là mô hình đổi theo. Toàn bộ được ghi vào IfcBuilding (bộ `EOS_GiaDinh`) và `BAO-CAO.md`. Điều chưa rõ thì không
đoán: `khong_dung` (bỏ cột, ghi lý do) và `can_xac_nhan` (gắn cờ `VN_DuToan.CanXacNhan` cho tường gần vị trí ghi).
`thuoc_tinh` gán vật liệu, mác, mã định mức theo nhóm cấu kiện.

## Giới hạn hiện tại (0.2.0)
- Cửa kín giữa hai cột không có tường chủ thì dựng riêng; cửa trong nhà không nhãn lấy chiều cao giả định.
- Chưa xác định tường trong hay ngoài nhà, chưa có lưới trục, tọa độ VN-2000, sàn nhiều cao độ.
- Chưa dựng cầu thang, mái dốc, móng, giằng; chưa đọc cung (tường cong).
- Sàn chỉ lấy ô khép kín của lưới tim dầm; công-xôn, ram dốc, sàn lệch cốt cần bổ sung tay hoặc luật riêng.
- Kích thước là số đo hình học CAD (trạng thái S trong do-boc-loi), chưa đối chiếu với kích thước ghi.
- Nhãn và layer khác nhau giữa các đơn vị thiết kế: hồ sơ YAML phải được kỹ sư duyệt cho từng bộ.

## Kiểm thử
`make test-cad2ifc` (DXF dựng giả: cột, tường có cửa, tường xiên 30°, dầm có nhãn, sàn; đo lại từ IFC; GlobalId ổn định).
