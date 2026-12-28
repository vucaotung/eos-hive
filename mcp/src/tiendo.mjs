// Tính tiến độ thi công theo năng suất tổ đội và đường găng (CPM). Tính toán cố định, không gọi mạng, không đọc CSDL:
// agent trích công việc, khối lượng, năng suất (kèm nguồn) rồi gọi công cụ này, không tự nhẩm ngày. Không ghi tiến độ vào ERP.
// Thời gian và độ trễ tính bằng NGÀY LÀM VIỆC; ngày lịch suy ra từ lịch làm việc.
import { z } from 'zod';

const day = z.string().regex(/^\d{4}-\d{2}-\d{2}$/).refine((s) => { const t = new Date(`${s}T00:00:00Z`); return !Number.isNaN(+t) && t.toISOString().slice(0, 10) === s; }, 'ngày không có thật');
const ma = z.string().regex(/^[A-Za-z0-9_.-]{1,30}$/);
const LOAI = ['FS', 'SS', 'FF'];

export const tienDoShape = {
  du_an: z.string().max(300).optional(),
  ngay_bat_dau: day,
  thu_lam_viec: z.array(z.number().int().min(0).max(6)).min(1).max(7).default([1, 2, 3, 4, 5, 6]).describe('Thứ làm việc trong tuần: 0 = Chủ nhật, 1 = thứ Hai … 6 = thứ Bảy'),
  ngay_nghi: z.array(day).max(200).default([]).describe('Ngày nghỉ lễ, nghỉ Tết, ngày dừng thi công'),
  han_hop_dong: day.optional().describe('Ngày phải hoàn thành theo hợp đồng hoặc hồ sơ mời thầu'),
  cong_viec: z.array(z.object({
    ma, ten: z.string().min(1).max(300),
    khoi_luong: z.number().positive().max(1e9).optional(), don_vi: z.string().max(30).optional(),
    nang_suat: z.number().positive().max(1e9).optional().describe('Khối lượng một tổ làm được trong một ngày'),
    so_to: z.number().int().min(1).max(100).default(1),
    so_ngay: z.number().int().min(0).max(2000).optional().describe('Nhập trực tiếp số ngày làm việc (0 = mốc) khi không tính từ năng suất'),
    truoc: z.array(z.object({ ma, kieu: z.enum(LOAI).default('FS'), tre: z.number().int().min(0).max(365).default(0) })).max(30).default([])
      .describe('Việc phải trước. FS: xong rồi mới bắt đầu; SS: cùng bắt đầu; FF: cùng kết thúc. tre: số ngày làm việc chờ thêm'),
    nguon: z.string().min(2).max(300).describe('Nguồn khối lượng và năng suất/số ngày'),
  })).min(1).max(300),
};

export function tinhTienDo(input) {
  const v = z.object(tienDoShape).parse(input);
  const map = new Map();
  for (const c of v.cong_viec) { if (map.has(c.ma)) throw new Error(`trùng mã công việc ${c.ma}`); map.set(c.ma, { ...c, sau: [] }); }
  const thieu = [];
  for (const c of map.values()) {
    if (c.so_ngay !== undefined) c.d = c.so_ngay;
    else if (c.khoi_luong !== undefined && c.nang_suat !== undefined) c.d = Math.max(1, Math.ceil(c.khoi_luong / (c.nang_suat * c.so_to) - 1e-9));
    else thieu.push(`${c.ma} ${c.ten}: thiếu ${c.khoi_luong === undefined ? 'khối lượng' : 'năng suất'} hoặc số ngày`);
    for (const p of c.truoc) {
      if (!map.has(p.ma)) throw new Error(`công việc ${c.ma} đứng sau mã không có: ${p.ma}`);
      map.get(p.ma).sau.push({ c, kieu: p.kieu, tre: p.tre });
    }
  }
  // thứ tự tô-pô; còn sót là có vòng lặp
  const deg = new Map([...map.values()].map((c) => [c.ma, c.truoc.length]));
  const order = [], q = [...map.values()].filter((c) => !c.truoc.length);
  while (q.length) { const c = q.shift(); order.push(c); for (const s of c.sau) { const n = deg.get(s.c.ma) - 1; deg.set(s.c.ma, n); if (!n) q.push(s.c); } }
  if (order.length < map.size) throw new Error(`quan hệ trước/sau bị lặp vòng ở: ${[...map.keys()].filter((k) => deg.get(k) > 0).join(', ')}`);
  // thiếu thời gian thì không tính ngày: ngày tính từ dữ liệu thiếu sẽ sai mà trông như đúng
  if (thieu.length) return { ban_nhap: true, trang_thai: 'CẦN LÀM RÕ', can_lam_ro: thieu, markdown: `# TIẾN ĐỘ THI CÔNG — BẢN NHÁP\n\n**CẦN LÀM RÕ** (chưa tính ngày):\n${thieu.map((x) => `- ${x}`).join('\n')}\n` };

  for (const c of order) {
    c.bd = 0;
    for (const p of c.truoc) {
      const a = map.get(p.ma);
      c.bd = Math.max(c.bd, p.kieu === 'FS' ? a.kt + p.tre : p.kieu === 'SS' ? a.bd + p.tre : a.kt + p.tre - c.d);
    }
    c.kt = c.bd + c.d;   // [bd, kt) theo chỉ số ngày làm việc
  }
  const tong = Math.max(...order.map((c) => c.kt));
  for (const c of [...order].reverse()) {
    c.ktMuon = tong;
    for (const s of c.sau) c.ktMuon = Math.min(c.ktMuon, s.kieu === 'FS' ? s.c.bdMuon - s.tre : s.kieu === 'SS' ? s.c.bdMuon - s.tre + c.d : s.c.ktMuon - s.tre);
    c.bdMuon = c.ktMuon - c.d; c.du_phong = c.bdMuon - c.bd;
  }
  const lam = new Set(v.thu_lam_viec), nghi = new Set(v.ngay_nghi), lich = [];
  for (let t = Date.parse(`${v.ngay_bat_dau}T00:00:00Z`), n = 0; lich.length <= tong; t += 86400000) {
    if (++n > 100000) throw new Error('tiến độ quá dài hoặc lịch không có ngày làm việc');
    const s = new Date(t).toISOString().slice(0, 10);
    if (lam.has(new Date(t).getUTCDay()) && !nghi.has(s)) lich.push(s);
  }
  const bang = order.map((c) => ({
    ma: c.ma, ten: c.ten, so_ngay: c.d, so_to: c.so_to, bat_dau: c.d ? lich[c.bd] : lich[Math.max(0, c.bd - 1)], ket_thuc: lich[Math.max(c.d ? c.bd : 0, c.kt - 1)],
    du_phong: c.du_phong, gang: c.du_phong === 0, truoc: c.truoc.map((p) => `${p.ma}${p.kieu === 'FS' && !p.tre ? '' : ` ${p.kieu}${p.tre ? `+${p.tre}` : ''}`}`).join(', '), nguon: c.nguon,
  }));
  const hoanThanh = lich[Math.max(0, tong - 1)];
  const vuot = v.han_hop_dong ? Math.max(0, Math.round((Date.parse(hoanThanh) - Date.parse(v.han_hop_dong)) / 86400000)) : null;
  const trang_thai = vuot === null ? 'CẦN LÀM RÕ' : vuot > 0 ? 'KHÔNG ĐẠT' : 'ĐẠT';
  const ketLuan = vuot === null ? 'chưa có hạn hợp đồng để so' : vuot > 0 ? `vượt hạn ${v.han_hop_dong} là ${vuot} ngày lịch` : `trong hạn ${v.han_hop_dong}`;
  const cell = (s) => String(s).replace(/\|/g, '/').replace(/\n/g, ' ');
  const markdown = [
    '# TIẾN ĐỘ THI CÔNG — BẢN NHÁP (kỹ sư kiểm tra trước khi duyệt)', '',
    `- Dự án: ${cell(v.du_an || '')}`, `- Bắt đầu ${bang.length ? lich[0] : ''}, hoàn thành ${hoanThanh}, ${tong} ngày làm việc`, `- **${trang_thai}**: ${ketLuan}`,
    `- Công việc găng: ${bang.filter((b) => b.gang).map((b) => b.ma).join(', ')}`, '',
    '| Mã | Công việc | Số ngày | Số tổ | Bắt đầu | Kết thúc | Dự phòng (ngày) | Găng | Việc trước | Nguồn |', '|---|---|---|---|---|---|---|---|---|---|',
    ...bang.map((b) => `| ${b.ma} | ${cell(b.ten)} | ${b.so_ngay} | ${b.so_to} | ${b.bat_dau} | ${b.ket_thuc} | ${b.du_phong} | ${b.gang ? 'Có' : ''} | ${b.truoc} | ${cell(b.nguon)} |`), '',
    'Số ngày, độ trễ và dự phòng tính theo ngày làm việc. Chưa xét trùng tổ đội, máy và mặt bằng giữa các việc song song.', '',
  ].join('\n');
  return { ban_nhap: true, trang_thai, so_ngay_lam_viec: tong, ngay_hoan_thanh: hoanThanh, vuot_han_ngay: vuot, gang: bang.filter((b) => b.gang).map((b) => b.ma), cong_viec: bang, markdown };
}
