// Soát hồ sơ thanh toán một đợt của hợp đồng xây dựng (9 tiêu chí). Tính toán cố định, không gọi mạng, không đọc CSDL:
// agent trích số liệu từ hồ sơ (kèm nguồn từng dòng) rồi gọi công cụ này để tính lại, không tự nhẩm.
// Dựa trên bộ "soát hồ sơ thanh toán" anh Tùng gửi (14/12/2026), sửa: tiền làm tròn đến đồng, thu hồi tạm ứng không vượt số dư,
// thiếu khối lượng nghiệm thu thì CẦN LÀM RÕ (không coi bằng khối lượng đề nghị), có VAT.
import { z } from 'zod';

const rate = z.number().min(0).max(1);
const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);
const qty = z.number().min(0).max(1e9);
const money = z.number().min(0).max(1e13);
const src = z.string().min(2).max(300);

export const hangMucShape = z.object({
  ten: z.string().min(1).max(300),
  don_vi: z.string().min(1).max(30),
  khoi_luong_de_nghi: qty,
  khoi_luong_nghiem_thu: qty.optional(),
  khoi_luong_thiet_ke: qty.optional(),
  don_gia_de_nghi: money,
  don_gia_hop_dong: money.optional().describe('Đơn giá trong phụ lục hợp đồng; với phát sinh là đơn giá được duyệt bằng văn bản'),
  phat_sinh: z.boolean().default(false),
  phe_duyet_van_ban: z.boolean().default(false).describe('Phát sinh có văn bản phê duyệt (phụ lục/lệnh thay đổi) trước khi thi công'),
  nguon: src.describe('Nguồn số liệu: tệp + điều/ô/dòng (biên bản nghiệm thu, phụ lục đơn giá…)'),
});

export const soatShape = {
  du_an: z.string().max(300).optional(),
  hop_dong: z.object({
    so_hop_dong: z.string().max(100).optional(),
    ty_le_thu_hoi_tam_ung: rate,
    ty_le_giu_lai_bao_hanh: rate,
    vat: rate.default(0).describe('Thuế suất VAT, ví dụ 0.08 hoặc 0.1; 0 nếu đơn giá đã gồm VAT'),
    don_gia_gom_vat: z.boolean().default(true),
    nguon_thu_hoi: src, nguon_giu_lai: src,
  }),
  dot: z.object({
    so_dot: z.number().int().min(1).max(999),
    ty_le_thu_hoi_de_nghi: rate,
    ty_le_giu_lai_de_nghi: rate,
    ngay_nghiem_thu: day.optional(),
    ngay_thi_cong_nhat_ky: day.optional(),
    ngay_du_kien_thanh_toan: day.optional(),
    co_ho_so_dot_truoc: z.boolean().default(false),
    bao_lanh_tam_ung: z.object({ het_han: day.optional(), so_du_tam_ung: money.optional() }).default({}),
    ho_so_can_co: z.array(z.string().max(200)).max(50).default([]),
    ho_so_da_co: z.array(z.string().max(200)).max(50).default([]),
    hang_muc: z.array(hangMucShape).min(1).max(500),
  }),
};

const dong = (n) => Math.round(n);
export const vnd = (n) => `${dong(n).toLocaleString('vi-VN')} đ`;
const fmtQ = (q) => String(Math.round(q * 1000) / 1000).replace('.', ',');

export function soatThanhToan(input) {
  const { hop_dong: hd, dot } = z.object(soatShape).parse(input);
  const rows = [];
  const add = (trang_thai, hang_muc, phat_hien, dieu_chinh, nguon) => rows.push({ trang_thai, hang_muc, phat_hien, dieu_chinh: dong(dieu_chinh), nguon });
  let deNghi = 0, sauSoat = 0;

  for (const h of dot.hang_muc) {
    const tienDn = dong(h.khoi_luong_de_nghi * h.don_gia_de_nghi);
    deNghi += tienDn;
    if (h.phat_sinh && !h.phe_duyet_van_ban) {   // tiêu chí 3
      add('KHÔNG ĐẠT', h.ten, `Phát sinh ${fmtQ(h.khoi_luong_de_nghi)} ${h.don_vi} chưa có văn bản phê duyệt trước khi thi công`, -tienDn, h.nguon);
      continue;
    }
    if (h.khoi_luong_nghiem_thu === undefined) {  // không coi khối lượng đề nghị là đã nghiệm thu
      add('CẦN LÀM RÕ', h.ten, `Chưa có khối lượng nghiệm thu cho ${fmtQ(h.khoi_luong_de_nghi)} ${h.don_vi}; tạm chưa tính vào giá trị sau soát`, -tienDn, h.nguon);
      continue;
    }
    if (h.don_gia_hop_dong === undefined) {
      add('CẦN LÀM RÕ', h.ten, h.phat_sinh ? 'Phát sinh đã duyệt nhưng chưa có đơn giá được duyệt' : 'Không tìm thấy đơn giá trong phụ lục hợp đồng', -tienDn, h.nguon);
      continue;
    }
    let loi = false;
    const gioiHan = [h.khoi_luong_nghiem_thu];
    if (h.khoi_luong_thiet_ke !== undefined) gioiHan.push(h.khoi_luong_thiet_ke);
    else if (!h.phat_sinh) add('CẦN LÀM RÕ', h.ten, 'Thiếu khối lượng thiết kế để đối chiếu', 0, h.nguon);
    const klDuoc = Math.min(h.khoi_luong_de_nghi, ...gioiHan);   // tiêu chí 1
    const giaTri = dong(klDuoc * h.don_gia_hop_dong);
    sauSoat += giaTri;
    if (h.khoi_luong_de_nghi > klDuoc + 1e-9) {
      add('KHÔNG ĐẠT', h.ten, `Khối lượng đề nghị ${fmtQ(h.khoi_luong_de_nghi)} ${h.don_vi} vượt nghiệm thu/thiết kế ${fmtQ(klDuoc)} ${h.don_vi}`,
        -dong((h.khoi_luong_de_nghi - klDuoc) * h.don_gia_hop_dong), h.nguon);
      loi = true;
    }
    if (h.don_gia_de_nghi !== h.don_gia_hop_dong) {   // tiêu chí 2
      add('KHÔNG ĐẠT', h.ten, `Đơn giá đề nghị ${vnd(h.don_gia_de_nghi)} khác hợp đồng ${vnd(h.don_gia_hop_dong)} (khối lượng ${fmtQ(klDuoc)} ${h.don_vi})`,
        -dong(klDuoc * (h.don_gia_de_nghi - h.don_gia_hop_dong)), h.nguon);
      loi = true;
    }
    if (!loi) add('ĐẠT', h.ten, `${fmtQ(h.khoi_luong_de_nghi)} ${h.don_vi} × ${vnd(h.don_gia_de_nghi)} khớp nghiệm thu và đơn giá hợp đồng`, 0, h.nguon);
  }

  const vatHs = hd.don_gia_gom_vat ? 0 : hd.vat;
  const deNghiVat = dong(deNghi * (1 + vatHs)), sauSoatVat = dong(sauSoat * (1 + vatHs));
  const soDu = dot.bao_lanh_tam_ung.so_du_tam_ung;

  // tiêu chí 4: thu hồi tạm ứng = tỷ lệ hợp đồng × giá trị sau soát, không vượt số dư tạm ứng
  const thuHoiDung = dong(Math.min(hd.ty_le_thu_hoi_tam_ung * sauSoatVat, soDu ?? Infinity));
  const thuHoiDn = dong(Math.min(dot.ty_le_thu_hoi_de_nghi * deNghiVat, soDu ?? Infinity));
  if (dot.ty_le_thu_hoi_de_nghi !== hd.ty_le_thu_hoi_tam_ung)
    add('KHÔNG ĐẠT', 'Thu hồi tạm ứng', `Đề nghị thu hồi ${dot.ty_le_thu_hoi_de_nghi * 100}% thay vì ${hd.ty_le_thu_hoi_tam_ung * 100}% theo hợp đồng`,
      -dong((hd.ty_le_thu_hoi_tam_ung - dot.ty_le_thu_hoi_de_nghi) * sauSoatVat), hd.nguon_thu_hoi);
  else add('ĐẠT', 'Thu hồi tạm ứng', `Thu hồi ${hd.ty_le_thu_hoi_tam_ung * 100}% đúng hợp đồng${soDu !== undefined && thuHoiDung >= soDu ? ' (đã chặn ở số dư tạm ứng)' : ''}`, 0, hd.nguon_thu_hoi);

  // tiêu chí 5
  const giuLaiDung = dong(hd.ty_le_giu_lai_bao_hanh * sauSoatVat);
  if (dot.ty_le_giu_lai_de_nghi !== hd.ty_le_giu_lai_bao_hanh)
    add('KHÔNG ĐẠT', 'Giữ lại bảo hành', `Đề nghị giữ lại ${dot.ty_le_giu_lai_de_nghi * 100}% thay vì ${hd.ty_le_giu_lai_bao_hanh * 100}% theo hợp đồng`,
      -dong((hd.ty_le_giu_lai_bao_hanh - dot.ty_le_giu_lai_de_nghi) * sauSoatVat), hd.nguon_giu_lai);
  else add('ĐẠT', 'Giữ lại bảo hành', `Giữ lại ${hd.ty_le_giu_lai_bao_hanh * 100}% đúng hợp đồng`, 0, hd.nguon_giu_lai);

  // tiêu chí 6
  if (dot.ngay_nghiem_thu && dot.ngay_thi_cong_nhat_ky && dot.ngay_nghiem_thu < dot.ngay_thi_cong_nhat_ky)
    add('KHÔNG ĐẠT', 'Ngày nghiệm thu', `Biên bản nghiệm thu ${dot.ngay_nghiem_thu} trước ngày thi công ghi nhật ký ${dot.ngay_thi_cong_nhat_ky}: làm rõ ngày và chữ ký thật`, 0, 'nhật ký công trường / biên bản nghiệm thu');
  else if (!dot.ngay_nghiem_thu || !dot.ngay_thi_cong_nhat_ky)
    add('CẦN LÀM RÕ', 'Ngày nghiệm thu', 'Thiếu ngày nghiệm thu hoặc ngày thi công trong nhật ký để đối chiếu', 0, 'nhật ký công trường / biên bản nghiệm thu');

  // tiêu chí 7, 9
  const bl = dot.bao_lanh_tam_ung;
  if (soDu > 0 && bl.het_han && dot.ngay_du_kien_thanh_toan && bl.het_han < dot.ngay_du_kien_thanh_toan)
    add('CẦN LÀM RÕ', 'Bảo lãnh tạm ứng', `Bảo lãnh hết hạn ${bl.het_han} trước ngày dự kiến thanh toán ${dot.ngay_du_kien_thanh_toan}, số dư tạm ứng còn ${vnd(soDu)}: cần gia hạn`, 0, 'bảo lãnh tạm ứng');
  if (soDu !== undefined && !dot.co_ho_so_dot_truoc)
    add('CẦN LÀM RÕ', 'Số dư tạm ứng', `Số dư tạm ứng ${vnd(soDu)} chưa đối chiếu được vì thiếu hồ sơ các đợt trước`, 0, 'hồ sơ thanh toán các đợt trước');

  // tiêu chí 8
  const norm = (s) => s.trim().toLowerCase();
  const daCo = new Set(dot.ho_so_da_co.map(norm));
  const thieu = dot.ho_so_can_co.filter((x) => !daCo.has(norm(x)));
  if (thieu.length) add('CẦN LÀM RÕ', 'Tính đầy đủ hồ sơ', 'Thiếu: ' + thieu.join(', '), 0, 'quy định nội bộ về hồ sơ thanh toán');

  const deNghiNhan = deNghiVat - thuHoiDn - dong(dot.ty_le_giu_lai_de_nghi * deNghiVat);
  const sauSoatNhan = sauSoatVat - thuHoiDung - giuLaiDung;
  const dem = { 'ĐẠT': 0, 'KHÔNG ĐẠT': 0, 'CẦN LÀM RÕ': 0 };
  for (const r of rows) dem[r.trang_thai]++;
  const tong = {
    gia_tri_de_nghi: deNghiVat, gia_tri_sau_soat: sauSoatVat, thu_hoi_tam_ung: thuHoiDung, giu_lai_bao_hanh: giuLaiDung,
    de_nghi_nhan: deNghiNhan, de_xuat_theo_hop_dong: sauSoatNhan, chenh_lech: deNghiNhan - sauSoatNhan,
    so_du_tam_ung_sau_dot: soDu === undefined ? null : soDu - thuHoiDung,
  };
  return { ban_nhap: true, so_dot: dot.so_dot, dem, tong, dong: rows, markdown: markdown(input.du_an, hd, dot, dem, tong, rows) };
}

function markdown(duAn, hd, dot, dem, t, rows) {
  const cell = (s) => String(s).replace(/\|/g, '/').replace(/\n/g, ' ');
  return [
    `# PHIẾU SOÁT THANH TOÁN ĐỢT ${dot.so_dot} — BẢN NHÁP (kỹ sư kiểm tra trước khi ký)`, '',
    `- Dự án / hợp đồng: ${cell(duAn || '')} / ${cell(hd.so_hop_dong || '')}`,
    `- Kết quả: **${dem['KHÔNG ĐẠT']} KHÔNG ĐẠT, ${dem['CẦN LÀM RÕ']} CẦN LÀM RÕ, ${dem['ĐẠT']} ĐẠT**`,
    `- Giá trị đề nghị: ${vnd(t.gia_tri_de_nghi)}; sau soát: ${vnd(t.gia_tri_sau_soat)}${hd.don_gia_gom_vat ? '' : ` (đã cộng VAT ${hd.vat * 100}%)`}`,
    `- Số tiền nhà thầu đề nghị nhận: ${vnd(t.de_nghi_nhan)}; đề xuất theo hợp đồng: ${vnd(t.de_xuat_theo_hop_dong)}; chênh lệch: ${vnd(t.chenh_lech)}`,
    `- Thu hồi tạm ứng đề xuất: ${vnd(t.thu_hoi_tam_ung)}; giữ lại bảo hành: ${vnd(t.giu_lai_bao_hanh)}${t.so_du_tam_ung_sau_dot === null ? '' : `; số dư tạm ứng sau đợt: ${vnd(t.so_du_tam_ung_sau_dot)}`}`,
    '- Dòng điều chỉnh thu hồi/giữ lại tính trên giá trị sau soát, nên cộng các dòng điều chỉnh không bằng đúng chênh lệch số tiền nhận.', '',
    '| Trạng thái | Hạng mục | Phát hiện | Điều chỉnh | Nguồn |', '|---|---|---|---|---|',
    ...rows.map((r) => `| ${r.trang_thai} | ${cell(r.hang_muc)} | ${cell(r.phat_hien)} | ${vnd(r.dieu_chinh)} | ${cell(r.nguon)} |`), '',
    'Phiếu chỉ đề xuất điều chỉnh, không sửa số của nhà thầu. Duyệt chi: Tùng (G7), chỉ sau khi nghiệm thu (G6).', '',
    'Kỹ sư soát: ....................  Ngày: ............  Chữ ký: ....................',
  ].join('\n') + '\n';
}
