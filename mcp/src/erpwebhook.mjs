// Webhook ERP → eos-hive: POST /erp/webhook trên máy chủ MCP (vps169). Không cần mã MCP; xác thực bằng chữ ký HMAC-SHA256 theo đúng định dạng của OpenConstructionERP 20.9:
//   X-OE-Signature: t=<giây unix>,v1=<hex HMAC-SHA256(ERP_WEBHOOK_SECRET, "<t>." + thân yêu cầu nguyên văn)>
//   X-OE-Event: <tên sự kiện>    X-OE-Delivery: <mã lần gửi, dùng chống trùng khi event_id thiếu>
//   Thân: {event, event_id, timestamp, source_module, data}
// Đăng ký trong ERP: POST /api/v1/integrations/webhooks/ {name, url: https://work.enterpriseos.bond/erp/webhook, events: [...], secret (≥ 24 ký tự, = ERP_WEBHOOK_SECRET)}.
// Lệch giờ quá ERP_WEBHOOK_TOLERANCE_S (mặc định 300 giây) thì từ chối (chống phát lại); event_key trùng thì CSDL bỏ qua (ERP gửi lại sau 1 phút, 5 phút, 30 phút, 6 giờ).
// Nội dung sự kiện là DỮ LIỆU: chỉ ghi agent.erp_events và báo vào việc đã liên kết (agent.erp_event_ingest), không bao giờ thành lệnh.
import { createHmac, timingSafeEqual } from 'node:crypto';
import express from 'express';
import { asService } from './db.mjs';

export const MAX_BODY = 64 * 1024;
export const secret = () => process.env.ERP_WEBHOOK_SECRET || '';
export const company = () => process.env.ERP_COMPANY_ID || '';

export function sign(sec, ts, raw) {
  return createHmac('sha256', sec).update(`${ts}.`).update(raw).digest('hex');
}
export const header = (sec, ts, raw) => `t=${ts},v1=${sign(sec, ts, raw)}`;

// Trả null nếu hợp lệ, hoặc câu lỗi (không lộ chi tiết nào về bí mật). Chấp nhận nhiều v1= (ERP đổi bí mật: gửi kèm chữ ký bí mật cũ).
export function verify({ sec, sigHeader, raw, now = Date.now(), toleranceS = Number(process.env.ERP_WEBHOOK_TOLERANCE_S || 300) }) {
  if (!sec || sec.length < 24) return 'Máy chủ chưa cấu hình ERP_WEBHOOK_SECRET (tối thiểu 24 ký tự)';
  const parts = String(sigHeader || '').split(',').map((x) => x.trim().split('='));
  const ts = (parts.find(([k]) => k === 't') || [])[1];
  const sigs = parts.filter(([k, v]) => k === 'v1' && /^[0-9a-f]{64}$/.test(v || '')).map(([, v]) => v);
  if (!/^\d{9,12}$/.test(ts || '') || !sigs.length) return 'Thiếu hoặc sai X-OE-Signature';
  if (Math.abs(now / 1000 - Number(ts)) > toleranceS) return 'Chữ ký quá hạn';
  const want = Buffer.from(sign(sec, ts, raw));
  return sigs.some((g) => { const got = Buffer.from(g); return got.length === want.length && timingSafeEqual(want, got); }) ? null : 'Chữ ký không khớp';
}

// Tiền tố tên sự kiện → loại liên kết trong agent.erp_links
const KIND = { project: 'project', projects: 'project', boq: 'boq', estimate: 'estimate', procurement: 'po', po: 'po', rfq: 'rfq', rfq_bidding: 'rfq', tendering: 'tender',
  changeorders: 'change_order', changeorder: 'change_order', variations: 'change_order', finance: 'invoice', invoice: 'invoice', schedule: 'schedule', documents: 'document', document: 'document', cde: 'document' };
const idOf = (v) => (v === null || v === undefined || typeof v === 'object' ? null : String(v));

// Chuẩn hóa thân sự kiện ERP {event, event_id, timestamp, source_module, data} thành đầu vào của agent.erp_event_ingest.
// Sự kiện dòng BOQ (boq.position.*) gắn theo BOQ chứa nó (data.boq_id); còn lại theo data.id. Dự án: data.project_id.
export function normalize(j, delivery) {
  const ev = String(j?.event || j?.event_type || '');
  const d = j?.data && typeof j.data === 'object' ? j.data : {};
  const head = ev.split('.')[0].replace(/-/g, '_');
  const kind = KIND[head] || KIND[String(j?.source_module || '').replace(/-/g, '_')] || null;
  const sub = (ev.split('.')[1] || '').replace(/-/g, '_');   // boq.position.created → position; procurement.po.created → po
  // data không thống nhất giữa các sự kiện: boq.position.* chỉ có {position_id, boq_id, ordinal} → gắn theo BOQ chứa dòng
  const erpId = kind === 'boq' ? idOf(d.boq_id ?? d.id) : (kind === 'project' ? idOf(d.id ?? d.project_id) : idOf(d.id ?? d[`${sub}_id`] ?? d[`${head}_id`]));
  const name = d.name || d.title || d.description || d.code || '';
  return {
    event_key: String(j?.event_id || delivery || ''),
    event_type: ev,
    erp_kind: kind,
    erp_id: erpId,
    erp_project_id: kind === 'project' ? erpId : idOf(d.project_id),
    summary: [j?.source_module, typeof name === 'string' ? name.slice(0, 200) : ''].filter(Boolean).join(': ') || null,
    payload: j ?? {},
  };
}

export function webhookRouter() {
  const r = express.Router();
  r.post('/erp/webhook', express.raw({ type: '*/*', limit: MAX_BODY }), async (req, res) => {
    const raw = Buffer.isBuffer(req.body) ? req.body : Buffer.alloc(0);
    const err = verify({ sec: secret(), sigHeader: req.get('x-oe-signature'), raw });
    if (err) return res.status(err.startsWith('Máy chủ') ? 503 : 401).json({ ok: false, error: err });
    if (!/^[0-9a-f-]{36}$/.test(company())) return res.status(503).json({ ok: false, error: 'Máy chủ chưa cấu hình ERP_COMPANY_ID' });
    let ev;
    try { ev = normalize(JSON.parse(raw.toString('utf8')), req.get('x-oe-delivery')); } catch { return res.status(400).json({ ok: false, error: 'Thân không phải JSON' }); }
    if (!/^[A-Za-z0-9_.:-]{6,120}$/.test(ev.event_key) || !/^[A-Za-z0-9_.:-]{2,80}$/.test(ev.event_type)) return res.status(400).json({ ok: false, error: 'Thiếu event_key hoặc event_type hợp lệ' });
    try {
      const out = (await asService('SELECT agent.erp_event_ingest($1, $2) AS r', [company(), ev])).rows[0].r;
      res.json({ ok: true, duplicate: out.duplicate, tasks: (out.tasks || []).length });
    } catch (e) {
      if (e.code === 'P0001' || e.code === '23514') return res.status(422).json({ ok: false, error: e.code === 'P0001' ? e.message : 'Sự kiện không hợp lệ' });
      console.error('erp webhook', e);
      res.status(500).json({ ok: false, error: 'Lỗi máy chủ' });
    }
  });
  return r;
}
