// Soát hồ sơ thanh toán: ví dụ đợt 3 của bộ mẫu (số liệu mô phỏng) phải ra đúng số mẫu, cộng các lỗi đã sửa.
import test from 'node:test';
import assert from 'node:assert/strict';
import { soatThanhToan } from '../src/thanhtoan.mjs';

const mau = () => ({
  du_an: 'Nhà lớp học 3 tầng (MÔ PHỎNG)',
  hop_dong: { so_hop_dong: '12/2026/HĐ-XD', ty_le_thu_hoi_tam_ung: 0.2, ty_le_giu_lai_bao_hanh: 0.05, nguon_thu_hoi: 'hợp đồng điều khoản tạm ứng', nguon_giu_lai: 'hợp đồng điều 6.2' },
  dot: {
    so_dot: 3, ty_le_thu_hoi_de_nghi: 0.15, ty_le_giu_lai_de_nghi: 0.05,
    ngay_nghiem_thu: '2026-11-12', ngay_thi_cong_nhat_ky: '2026-11-14', ngay_du_kien_thanh_toan: '2026-12-12', co_ho_so_dot_truoc: false,
    bao_lanh_tam_ung: { het_han: '2026-11-30', so_du_tam_ung: 1808000000 },
    ho_so_can_co: ['đề nghị thanh toán', 'biên bản nghiệm thu khối lượng', 'bảo lãnh tạm ứng'],
    ho_so_da_co: ['đề nghị thanh toán', 'biên bản nghiệm thu khối lượng', 'bảo lãnh tạm ứng'],
    hang_muc: [
      { ten: 'Bê tông dầm sàn tầng 2', don_vi: 'm3', khoi_luong_de_nghi: 104.8, khoi_luong_nghiem_thu: 96.4, khoi_luong_thiet_ke: 96.4, don_gia_de_nghi: 2380000, don_gia_hop_dong: 2380000, nguon: 'BBNT' },
      { ten: 'Ván khuôn', don_vi: 'm2', khoi_luong_de_nghi: 612, khoi_luong_nghiem_thu: 612, khoi_luong_thiet_ke: 612, don_gia_de_nghi: 215000, don_gia_hop_dong: 215000, nguon: 'BBNT + PL' },
      { ten: 'Thép CB400-V', don_vi: 'kg', khoi_luong_de_nghi: 11850, khoi_luong_nghiem_thu: 11850, khoi_luong_thiet_ke: 11850, don_gia_de_nghi: 20600, don_gia_hop_dong: 19800, nguon: 'PL đơn giá' },
      { ten: 'Xây gạch tầng 1', don_vi: 'm2', khoi_luong_de_nghi: 58.2, khoi_luong_nghiem_thu: 58.2, khoi_luong_thiet_ke: 58.2, don_gia_de_nghi: 1720000, don_gia_hop_dong: 1720000, nguon: 'BBNT + PL' },
      { ten: 'Đào hố thang máy phát sinh', don_vi: 'm3', khoi_luong_de_nghi: 120, don_gia_de_nghi: 85000, phat_sinh: true, phe_duyet_van_ban: false, nguon: 'nhật ký: chỉ đạo miệng' },
    ],
  },
});

test('ví dụ đợt 3 ra đúng số của bộ mẫu, tiền là số nguyên đồng', () => {
  const r = soatThanhToan(mau());
  // bộ mẫu ra 2 CẦN LÀM RÕ; thêm 1 vì mẫu là đợt 3 mà không có khối lượng đã thanh toán các đợt trước
  assert.deepEqual(r.dem, { 'ĐẠT': 3, 'KHÔNG ĐẠT': 5, 'CẦN LÀM RÕ': 3 });
  assert.equal(r.tong.gia_tri_de_nghi, 735418000);
  assert.equal(r.tong.gia_tri_sau_soat, 695746000);
  assert.equal(r.tong.de_nghi_nhan, 588334400);
  assert.equal(r.tong.de_xuat_theo_hop_dong, 521809500);
  assert.equal(r.tong.chenh_lech, 66524900);
  assert.equal(r.dong[0].dieu_chinh, -19992000);
  for (const d of r.dong) assert.ok(Number.isInteger(d.dieu_chinh));
  assert.match(r.markdown, /BẢN NHÁP/);
  assert.match(r.markdown, /Tùng \(G7\)/);
});
test('thu hồi tạm ứng không vượt số dư', () => {
  const m = mau(); m.dot.bao_lanh_tam_ung.so_du_tam_ung = 50000000; m.dot.ty_le_thu_hoi_de_nghi = 0.2;
  const r = soatThanhToan(m);
  assert.equal(r.tong.thu_hoi_tam_ung, 50000000);
  assert.equal(r.tong.so_du_tam_ung_sau_dot, 0);
});
test('thiếu khối lượng nghiệm thu: CẦN LÀM RÕ, không tính vào sau soát', () => {
  const m = mau(); m.dot.hang_muc[4] = { ten: 'Phát sinh đã duyệt', don_vi: 'm3', khoi_luong_de_nghi: 10, don_gia_de_nghi: 100000, don_gia_hop_dong: 100000, phat_sinh: true, phe_duyet_van_ban: true, nguon: 'PL 02' };
  const r = soatThanhToan(m);
  const d = r.dong.find((x) => x.hang_muc === 'Phát sinh đã duyệt');
  assert.equal(d.trang_thai, 'CẦN LÀM RÕ');
  assert.equal(r.tong.gia_tri_sau_soat, 695746000);
});
test('VAT cộng khi đơn giá chưa gồm VAT', () => {
  const m = mau(); m.hop_dong.vat = 0.08; m.hop_dong.don_gia_gom_vat = false;
  const r = soatThanhToan(m);
  assert.equal(r.tong.gia_tri_sau_soat, Math.round(695746000 * 1.08));
  assert.match(r.markdown, /VAT 8%/);
});
test('thiếu hồ sơ và số liệu sai kiểu bị từ chối', () => {
  const m = mau(); m.dot.ho_so_da_co = ['đề nghị thanh toán'];
  assert.match(soatThanhToan(m).dong.at(-1).phat_hien, /Thiếu: biên bản nghiệm thu khối lượng, bảo lãnh tạm ứng/);
  const b = mau(); b.dot.hang_muc[0].nguon = '';
  assert.throws(() => soatThanhToan(b));
  const c = mau(); c.hop_dong.ty_le_thu_hoi_tam_ung = 20;
  assert.throws(() => soatThanhToan(c));
});

const dongCua = (r, ten) => r.dong.filter((d) => d.hang_muc === ten);
test('khối lượng cộng dồn qua các đợt không vượt thiết kế', () => {
  const m = mau(); m.dot.hang_muc = [{ ten: 'Ván khuôn', don_vi: 'm2', khoi_luong_de_nghi: 400, khoi_luong_nghiem_thu: 400, khoi_luong_thiet_ke: 612, khoi_luong_da_thanh_toan: 400, don_gia_de_nghi: 215000, don_gia_hop_dong: 215000, nguon: 'BBNT' }];
  let r = soatThanhToan(m);
  const d = dongCua(r, 'Ván khuôn');
  assert.equal(d.length, 1); assert.equal(d[0].trang_thai, 'KHÔNG ĐẠT'); assert.equal(d[0].dieu_chinh, -188 * 215000);
  assert.match(d[0].phat_hien, /Cộng dồn 800 m2 .* vượt thiết kế 612 m2; đợt này chỉ còn 212 m2/);
  assert.equal(r.tong.gia_tri_sau_soat, 212 * 215000);
  assert.equal(dongCua(r, 'Khối lượng cộng dồn').length, 0);
  m.dot.hang_muc[0].khoi_luong_da_thanh_toan = 700;   // đợt trước đã trả quá thiết kế: đợt này 0, không âm
  assert.equal(soatThanhToan(m).tong.gia_tri_sau_soat, 0);
  m.dot.hang_muc[0].khoi_luong_da_thanh_toan = 212; assert.equal(dongCua(soatThanhToan(m), 'Ván khuôn')[0].trang_thai, 'ĐẠT');
  delete m.dot.hang_muc[0].khoi_luong_da_thanh_toan;
  assert.equal(dongCua(soatThanhToan(m), 'Khối lượng cộng dồn')[0].trang_thai, 'CẦN LÀM RÕ');
  m.dot.so_dot = 1; assert.equal(dongCua(soatThanhToan(m), 'Khối lượng cộng dồn').length, 0);
});
test('số dư tạm ứng đối chiếu với các đợt trước', () => {
  const chay = (so_dot, co, bl) => { const m = mau(); m.dot.so_dot = so_dot; m.dot.co_ho_so_dot_truoc = co; m.dot.bao_lanh_tam_ung = { het_han: '2027-12-31', ...bl }; return soatThanhToan(m); };
  const mot = (...a) => { const d = dongCua(chay(...a), 'Số dư tạm ứng'); assert.equal(d.length, 1); return d[0]; };
  assert.equal(mot(3, true, { so_du_tam_ung: 1808e6, tam_ung_ban_dau: 2496e6, da_thu_hoi_dot_truoc: 688e6 }).trang_thai, 'ĐẠT');
  const lech = mot(3, true, { so_du_tam_ung: 1808e6, tam_ung_ban_dau: 2496e6, da_thu_hoi_dot_truoc: 500e6 });
  assert.equal(lech.trang_thai, 'KHÔNG ĐẠT'); assert.match(lech.phat_hien, /1\.996\.000\.000/);
  assert.equal(mot(3, false, { so_du_tam_ung: 1808e6, tam_ung_ban_dau: 2496e6, da_thu_hoi_dot_truoc: 500e6 }).trang_thai, 'KHÔNG ĐẠT', 'lệch thì báo cả khi thiếu hồ sơ đợt trước');
  assert.match(mot(3, true, { so_du_tam_ung: 1808e6 }).phat_hien, /thiếu số tạm ứng ban đầu/);
  assert.match(mot(3, true, { so_du_tam_ung: 1808e6, tam_ung_ban_dau: 2496e6 }).phat_hien, /thiếu số đã thu hồi/);
  assert.match(mot(3, true, {}).phat_hien, /Chưa có số dư tạm ứng/);
  assert.equal(mot(3, true, { tam_ung_ban_dau: 100e6, da_thu_hoi_dot_truoc: 120e6 }).trang_thai, 'KHÔNG ĐẠT');
  assert.equal(mot(1, false, { so_du_tam_ung: 2496e6, tam_ung_ban_dau: 2496e6 }).trang_thai, 'ĐẠT', 'đợt 1 chưa có đợt trước');
  // không ghi số dư thì tính ra và vẫn chặn thu hồi ở số còn lại
  assert.equal(chay(3, true, { tam_ung_ban_dau: 2496e6, da_thu_hoi_dot_truoc: 2446e6 }).tong.thu_hoi_tam_ung, 50e6);
  const k = mau(); k.hop_dong.ty_le_thu_hoi_tam_ung = 0; k.dot.ty_le_thu_hoi_de_nghi = 0; k.dot.bao_lanh_tam_ung = {};
  assert.equal(dongCua(soatThanhToan(k), 'Số dư tạm ứng').length, 0, 'hợp đồng không tạm ứng');
});
test('bảo lãnh tạm ứng: thiếu ngày, sắp hết hạn, được miễn', () => {
  const chay = (bl, chi = '2026-12-12') => { const m = mau(); m.dot.bao_lanh_tam_ung = { so_du_tam_ung: 1808e6, ...bl }; m.dot.ngay_du_kien_thanh_toan = chi; return dongCua(soatThanhToan(m), 'Bảo lãnh tạm ứng'); };
  assert.match(chay({})[0].phat_hien, /chưa có ngày hết hạn bảo lãnh/);
  assert.equal(chay({ het_han: '2027-06-30' }).length, 0, 'còn xa ngày hết hạn');
  assert.match(chay({ het_han: '2027-01-11' })[0].phat_hien, /30 ngày sau ngày thanh toán.*chuẩn bị gia hạn/);
  assert.equal(chay({ het_han: '2027-01-12' }).length, 0);
  assert.equal(chay({ mien_bao_lanh_nguon: 'HĐ điều 7.3' }).length, 0);
  const m = mau(); delete m.dot.ngay_du_kien_thanh_toan;
  assert.match(dongCua(soatThanhToan(m), 'Bảo lãnh tạm ứng')[0].phat_hien, /chưa có ngày dự kiến thanh toán/);
});
test('hạng mục đã loại ở đợt trước mà đề nghị lại thì nêu ra', () => {
  const m = mau(); m.dot.hang_muc[1].da_loai_dot_truoc = { khoi_luong: 26, so_dot: 2, ly_do: 'vượt thiết kế' };
  const d = dongCua(soatThanhToan(m), 'Ván khuôn');
  assert.deepEqual(d.map((x) => x.trang_thai), ['CẦN LÀM RÕ', 'ĐẠT']); assert.match(d[0].phat_hien, /Đợt 2 đã loại 26 m2/);
});
