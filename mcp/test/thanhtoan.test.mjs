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
  assert.deepEqual(r.dem, { 'ĐẠT': 3, 'KHÔNG ĐẠT': 5, 'CẦN LÀM RÕ': 2 });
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
