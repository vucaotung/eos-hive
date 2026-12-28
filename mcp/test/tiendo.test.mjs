// Tính tiến độ: đường găng, dự phòng, lịch làm việc, thiếu dữ liệu.
import test from 'node:test';
import assert from 'node:assert/strict';
import { tinhTienDo } from '../src/tiendo.mjs';

const cv = (ma, so_ngay, truoc = [], o = {}) => ({ ma, ten: `Việc ${ma}`, so_ngay, truoc: truoc.map((p) => (typeof p === 'string' ? { ma: p } : p)), nguon: 'thử', ...o });
const by = (r, ma) => r.cong_viec.find((c) => c.ma === ma);

test('số ngày từ năng suất, đường găng, dự phòng, nghỉ Chủ nhật và ngày lễ', () => {
  const r = tinhTienDo({ ngay_bat_dau: '2027-01-04', ngay_nghi: ['2027-01-07'], han_hop_dong: '2027-01-16', cong_viec: [
    { ma: 'A', ten: 'Đào', khoi_luong: 100, don_vi: 'm3', nang_suat: 20, so_to: 2, nguon: 'BOQ' },   // 100/40 → 3 ngày
    cv('B', 5, ['A']), cv('C', 2, ['A']), cv('D', 1, ['B', 'C'])] });
  assert.equal(by(r, 'A').so_ngay, 3); assert.equal(by(r, 'A').ket_thuc, '2027-01-06');
  assert.equal(by(r, 'B').bat_dau, '2027-01-08', 'bỏ ngày nghỉ 07/01');
  assert.equal(by(r, 'B').ket_thuc, '2027-01-13', 'bỏ Chủ nhật 10/01');
  assert.deepEqual(r.gang, ['A', 'B', 'D']); assert.equal(by(r, 'C').du_phong, 3);
  assert.equal(r.ngay_hoan_thanh, '2027-01-14'); assert.equal(r.trang_thai, 'ĐẠT'); assert.equal(r.vuot_han_ngay, 0);
});
test('vượt hạn thì KHÔNG ĐẠT, không có hạn thì CẦN LÀM RÕ', () => {
  const b = { ngay_bat_dau: '2027-01-04', cong_viec: [cv('A', 6)] };
  const r = tinhTienDo({ ...b, han_hop_dong: '2027-01-07' }); assert.equal(r.trang_thai, 'KHÔNG ĐẠT'); assert.equal(r.vuot_han_ngay, 2);
  assert.equal(tinhTienDo(b).trang_thai, 'CẦN LÀM RÕ');
});
test('quan hệ SS, FF, độ trễ và mốc 0 ngày', () => {
  const r = tinhTienDo({ ngay_bat_dau: '2027-01-04', thu_lam_viec: [0, 1, 2, 3, 4, 5, 6], cong_viec: [
    cv('A', 10), cv('B', 4, [{ ma: 'A', kieu: 'SS', tre: 2 }]), cv('C', 3, [{ ma: 'A', kieu: 'FF', tre: 1 }]), cv('D', 2, [{ ma: 'A', tre: 7 }]), cv('M', 0, ['D'])] });
  assert.equal(by(r, 'B').bat_dau, '2027-01-06'); assert.equal(by(r, 'C').ket_thuc, '2027-01-14');
  assert.equal(by(r, 'D').bat_dau, '2027-01-21'); assert.equal(by(r, 'M').ket_thuc, '2027-01-22');
  assert.equal(r.so_ngay_lam_viec, 19); assert.deepEqual(r.gang, ['A', 'D', 'M']);
  assert.equal(by(r, 'B').du_phong, 13); assert.equal(by(r, 'C').du_phong, 8);
});
test('thiếu năng suất: CẦN LÀM RÕ, không tính ngày', () => {
  const r = tinhTienDo({ ngay_bat_dau: '2027-01-04', cong_viec: [cv('A', 2), { ma: 'B', ten: 'Xây', khoi_luong: 50, truoc: [{ ma: 'A' }], nguon: 'BOQ' }] });
  assert.equal(r.trang_thai, 'CẦN LÀM RÕ'); assert.match(r.can_lam_ro[0], /B Xây: thiếu năng suất/); assert.equal(r.cong_viec, undefined);
});
test('từ chối vòng lặp, mã trùng, mã không có, ngày không có thật', () => {
  const t = (cong_viec, o = {}) => () => tinhTienDo({ ngay_bat_dau: '2027-01-04', cong_viec, ...o });
  assert.throws(t([cv('A', 1, ['B']), cv('B', 1, ['A'])]), /lặp vòng ở: A, B/);
  assert.throws(t([cv('A', 1), cv('A', 1)]), /trùng mã/);
  assert.throws(t([cv('A', 1, ['X'])]), /mã không có: X/);
  assert.throws(t([cv('A', 1)], { ngay_bat_dau: '2027-02-30' }));
});
