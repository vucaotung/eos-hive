// Máy khách OpenConstructionERP (https://erp.enterpriseos.bond, bản 20.9) chạy ở máy chủ MCP trên vps169.
// Khóa chỉ nằm trong .env của MCP, như WeKnora; agent Hermes không bao giờ thấy khóa:
//   ERP_BASE_URL   gốc ERP, ví dụ https://erp.enterpriseos.bond (không có /api/v1)
//   ERP_API_KEY    khóa REST (X-API-Key: oe_…) CHỈ ĐỌC: tạo bằng POST /api/v1/users/me/api-keys/ với danh sách scope *.read (khóa để trống scope = toàn quyền chủ khóa, KHÔNG dùng)
//                  LƯU Ý ERP 20.9.0: phần lớn route REST (projects, boq, costs…) chỉ nhận JWT đăng nhập, KHÔNG nhận X-API-Key (401).
//                  Vì vậy dự án, BOQ, tiến độ, tài liệu được đọc qua công cụ CHỈ ĐỌC của MCP ERP (MCP_READ_ROUTES); REST chỉ còn cho tài nguyên MCP không có.
//   ERP_MCP_TOKEN  khóa MCP của ERP (/api/v1/mcp/tokens, can_propose = true) cho công cụ propose_* (đề xuất chờ người bấm Apply trong ERP)
// Hai lớp chặn, độc lập với quyền của khóa:
//   1. REST: chỉ GET, chỉ đường dẫn trong READ_ROUTES (danh sách CHO PHÉP), không bao giờ có từ khóa nguy hiểm (BLOCK_WORDS).
//   2. MCP của ERP: chỉ công cụ đọc trong MCP_READ_TOOLS và propose_* trong MCP_PROPOSE_TOOLS.
// Không có đường nào để publish, duyệt, ký, trao thầu, xóa, thanh toán hay ghi bút toán.
const base = () => (process.env.ERP_BASE_URL || '').replace(/\/+$/, '').replace(/\/api\/v1$/, '');
export const configured = () => Boolean(base() && process.env.ERP_API_KEY);
export const mcpConfigured = () => Boolean(base() && process.env.ERP_MCP_TOKEN);
export const DEFAULT_REGION = () => process.env.ERP_COST_REGION || 'VN_TT38_2026';
const TIMEOUT = () => Number(process.env.ERP_TIMEOUT_MS || 30_000);
const MAX_TEXT = 200_000;   // cắt kết quả quá dài trước khi đưa cho agent

export class ErpError extends Error { constructor(message, status) { super(message); this.status = status; } }

// Từ khóa không bao giờ được xuất hiện trong đường dẫn REST hay tên công cụ MCP (kể cả khi lỡ thêm vào danh sách cho phép)
export const BLOCK_WORDS = /(delete|remove|destroy|purge|clear|publish|transition|approve|reject|submit|issue|award|sign|release|execute|apply|pay|payout|settle|journal|ledger-post|post-|void|cancel|close|lock|import|export-to|bulk|seed|reprice|sync|install|upgrade|demo|reset|token|api-key|webhook|users|admin|password|login|auth)/i;

// Tên công cụ MCP: chặn hẹp hơn (công cụ đọc có tên như get_site_issues_summary)
export const TOOL_BLOCK = /(^|_)(delete|remove|purge|publish|approve|award|sign|pay|payment|journal|execute|apply|install|admin|token)s?(_|$)/i;

// Đường dẫn ĐỌC được phép (sau /api/v1). Tham số {id}: chữ, số, gạch, gạch dưới, chấm (không có "/" hay "..").
const ID = '(?=[^/]*[0-9])[A-Za-z0-9_.-]{1,80}';   // id luôn có ít nhất một chữ số (số, UUID): không trùng được đoạn tĩnh như "payments"
export const READ_ROUTES = [
  ['projects', `^/projects/$`], ['project', `^/projects/${ID}$`],
  ['boqs', `^/boq/boqs/$`], ['boq', `^/boq/boqs/${ID}$`], ['boq_structured', `^/boq/boqs/${ID}/structured/$`], ['boq_position', `^/boq/positions/${ID}$`],
  ['costs', `^/costs/$`], ['cost', `^/costs/${ID}$`], ['cost_autocomplete', `^/costs/autocomplete/$`],
  ['purchase_orders', `^/procurement/$`], ['purchase_order', `^/procurement/${ID}$`],
  ['requisitions', `^/procurement/requisitions/$`],
  ['goods_receipts', `^/procurement/goods-receipts/$`],
  ['rfqs', `^/rfq-bidding/$`], ['rfq', `^/rfq-bidding/${ID}$`],
  ['invoices', `^/finance/$`], ['invoice', `^/finance/${ID}$`],
  ['schedules', `^/schedule/schedules/$`], ['schedule', `^/schedule/schedules/${ID}$`], ['schedule_activities', `^/schedule/schedules/${ID}/activities/$`],
  ['tasks', `^/tasks/$`], ['task', `^/tasks/${ID}$`],
  ['change_orders', `^/changeorders/$`], ['change_order', `^/changeorders/${ID}$`],
  ['variations', `^/variations/$`], ['variation', `^/variations/${ID}$`],
  ['documents', `^/documents/$`], ['document', `^/documents/${ID}$`],
].map(([name, re]) => [name, new RegExp(re)]);
export const RESOURCES = READ_ROUTES.map(([n]) => n);
// Các đoạn tĩnh của đường dẫn được phép; đoạn khác là id
const STATIC = new Set(['projects', 'boq', 'boqs', 'positions', 'costs', 'autocomplete', 'procurement', 'requisitions', 'goods-receipts', 'rfq-bidding', 'finance', 'invoices',
  'schedule', 'schedules', 'activities', 'structured', 'tasks', 'changeorders', 'variations', 'documents']);

// Ánh xạ tên tài nguyên → đường dẫn (cho eos_erp_read)
const PATHS = {
  projects: () => '/projects/', project: (id) => `/projects/${id}`,
  boqs: () => '/boq/boqs/', boq: (id) => `/boq/boqs/${id}`, boq_structured: (id) => `/boq/boqs/${id}/structured/`, boq_position: (id) => `/boq/positions/${id}`,
  costs: () => '/costs/', cost: (id) => `/costs/${id}`, cost_autocomplete: () => '/costs/autocomplete/',
  purchase_orders: () => '/procurement/', purchase_order: (id) => `/procurement/${id}`,
  requisitions: () => '/procurement/requisitions/', goods_receipts: () => '/procurement/goods-receipts/',
  rfqs: () => '/rfq-bidding/', rfq: (id) => `/rfq-bidding/${id}`,
  invoices: () => '/finance/', invoice: (id) => `/finance/${id}`,
  schedules: () => '/schedule/schedules/', schedule: (id) => `/schedule/schedules/${id}`, schedule_activities: (id) => `/schedule/schedules/${id}/activities/`,
  tasks: () => '/tasks/', task: (id) => `/tasks/${id}`,
  change_orders: () => '/changeorders/', change_order: (id) => `/changeorders/${id}`,
  variations: () => '/variations/', variation: (id) => `/variations/${id}`,
  documents: () => '/documents/', document: (id) => `/documents/${id}`,
};
export const NEEDS_ID = new Set(Object.entries(PATHS).filter(([, f]) => f.length > 0).map(([k]) => k));
export function pathFor(resource, id) {
  const f = PATHS[resource];
  if (!f) throw new ErpError(`Tài nguyên ERP "${resource}" không được phép đọc`, 403);
  if (f.length && !new RegExp(`^${ID}$`).test(String(id ?? ''))) throw new ErpError(`Tài nguyên ${resource} cần id hợp lệ`, 400);
  return f(id);
}

// Tham số truy vấn: chỉ khóa chữ thường/số/gạch dưới, giá trị ngắn; không cho tham số ghi đè hành vi
const QKEY = /^[a-z][a-z0-9_]{0,40}$/;
export function cleanQuery(q) {
  const out = new URLSearchParams();
  for (const [k, v] of Object.entries(q || {})) {
    if (v === undefined || v === null || v === '') continue;
    if (!QKEY.test(k) || BLOCK_WORDS.test(k)) throw new ErpError(`Tham số "${k}" không được phép`, 400);
    out.set(k, String(v).slice(0, 200));
  }
  if (!out.has('limit')) out.set('limit', '50');
  if (Number(out.get('limit')) > 200 || !(Number(out.get('limit')) > 0)) out.set('limit', '200');
  return out;
}

// Kiểm một lời gọi REST trước khi gửi (xuất ra để kiểm thử)
export function assertReadable(method, path) {
  if (method !== 'GET') throw new ErpError('Chỉ được ĐỌC (GET) từ ERP', 403);
  if (path.includes('..') || path.includes('//') || /[?#%\\]/.test(path)) throw new ErpError('Đường dẫn ERP không hợp lệ', 400);
  const hit = READ_ROUTES.find(([, re]) => re.test(path));
  if (!hit) throw new ErpError(`Đường dẫn ERP ${path} không nằm trong danh sách được đọc`, 403);
  // phần tĩnh của đường dẫn (bỏ các id) không được chứa từ khóa nguy hiểm
  const fixed = path.split('/').filter((seg) => STATIC.has(seg)).join('/');
  if (BLOCK_WORDS.test(fixed)) throw new ErpError(`Đường dẫn ERP ${path} bị chặn`, 403);
  return hit[0];
}

const trim = (j) => { const s = JSON.stringify(j); return s.length <= MAX_TEXT ? j : { truncated: true, note: `Kết quả dài ${s.length} ký tự, đã cắt; thu hẹp bằng limit/offset hoặc bộ lọc`, head: s.slice(0, MAX_TEXT) }; };

async function http(method, url, headers, body) {
  let r;
  try {
    r = await fetch(url, { method, signal: AbortSignal.timeout(TIMEOUT()), redirect: 'error', headers: { Accept: 'application/json, text/event-stream', ...headers }, body });
  } catch (e) { throw new ErpError(`Không kết nối được ERP (${e.name === 'TimeoutError' ? 'quá thời gian' : 'lỗi mạng'})`, 502); }
  const text = await r.text();
  let j = null; try { j = JSON.parse(text); } catch { /* SSE hoặc văn bản */ }
  return { status: r.status, ok: r.ok, text, json: j, headers: r.headers };
}
const errMsg = (res) => {
  const d = res.json?.detail; const m = typeof d === 'string' ? d : (Array.isArray(d) ? d.map((x) => x.msg).join('; ') : res.json?.message);
  return `ERP ${res.status}: ${String(m || res.text || '').slice(0, 200)}`;
};

// Tài nguyên đọc qua công cụ chỉ đọc của MCP ERP (REST của ERP 20.9.0 không nhận khóa). Trả [tên công cụ, đối số] hoặc null.
const pid = (q) => { const v = q?.project_id; if (!v || !new RegExp(`^${ID}$`).test(String(v))) throw new ErpError('Cần project_id (dự án ERP; gắn dự án bằng eos_erp_link để tự điền)', 400); return String(v); };
const lim = (q, max) => Math.min(Math.max(Number(q?.limit) || 500, 1), max);
export const MCP_READ_ROUTES = {
  projects: () => ['list_projects', {}],
  project: (id) => ['get_project_summary', { project_id: id }],
  boqs: (_, q) => ['get_boq', { project_id: pid(q), limit: 1 }],
  boq: (id, q) => ['get_boq', { project_id: pid(q), boq_id: id, limit: lim(q, 2000) }],
  boq_structured: (id, q) => ['get_boq', { project_id: pid(q), boq_id: id, limit: lim(q, 2000) }],
  schedules: (_, q) => ['get_schedule', { project_id: pid(q), limit: lim(q, 2000) }],
  schedule: (id, q) => ['get_schedule', { project_id: pid(q), schedule_id: id, limit: lim(q, 2000) }],
  schedule_activities: (id, q) => ['get_schedule', { project_id: pid(q), schedule_id: id, limit: lim(q, 2000) }],
  documents: (_, q) => ['list_documents', { project_id: pid(q), ...(q.q ? { query: String(q.q).slice(0, 200) } : {}), ...(q.category ? { category: String(q.category).slice(0, 60) } : {}), limit: lim(q, 200) }],
};
export function mcpRouteFor(resource, id, query = {}) {
  const f = MCP_READ_ROUTES[resource];
  if (!f) return null;
  if (NEEDS_ID.has(resource) && !new RegExp(`^${ID}$`).test(String(id ?? ''))) throw new ErpError(`Tài nguyên ${resource} cần id hợp lệ`, 400);
  return f(id, query);
}

// Đọc một tài nguyên được phép: qua MCP nếu có công cụ tương ứng, không thì GET REST
export async function read(resource, { id, query } = {}) {
  cleanQuery(query);   // kiểm khóa/giá trị tham số cho cả hai đường
  const viaMcp = mcpConfigured() ? mcpRouteFor(resource, id, query || {}) : null;
  if (viaMcp) return mcpCall(viaMcp[0], viaMcp[1], 'read');
  if (!configured()) throw new ErpError('Máy chủ MCP chưa cấu hình ERP (ERP_BASE_URL, ERP_API_KEY)', 503);
  const path = pathFor(resource, id);
  assertReadable('GET', path);
  const qs = cleanQuery(query).toString();
  const res = await http('GET', `${base()}/api/v1${path}${qs ? `?${qs}` : ''}`, { 'X-API-Key': process.env.ERP_API_KEY });
  if (!res.ok) throw new ErpError(errMsg(res), res.status);
  return trim(res.json);
}

// Tìm đơn giá/định mức qua REST (công cụ search_cost_database của ERP MCP 20.9.0 lỗi "too many values to unpack")
// ERP 20.9.0 cần vá 1 dòng (erp_chat/tools.py handle_search_cwicr_database: `items, total, _ = await repo.search(...)`, docs/22) để công cụ MCP này chạy;
// công cụ MCP trả tối đa 20 dòng, không có offset. Không có khóa MCP thì thử REST.
export async function costSearch({ q, region, limit = 20, offset = 0 }) {
  if (mcpConfigured()) return mcpCall('search_cost_database', { query: String(q).slice(0, 200), region: region || DEFAULT_REGION() }, 'read');
  return read('costs', { query: { q, region: region || DEFAULT_REGION(), limit, offset } });
}

// ---------- MCP của ERP (POST /api/v1/mcp, JSON-RPC 2.0 không giữ phiên, Authorization: Bearer <khóa MCP>) ----------
// Khóa MCP (scope mcp.access + mcp.propose) KHÔNG gọi được REST; khóa REST không gọi được /mcp: vì vậy có hai khóa riêng.
// Mọi propose_* của ERP bắt buộc confidence và rationale; project_id để trống thì ERP lấy dự án đang mở trong app, nên máy chủ luôn truyền.
// Mô-đun Design của ERP (mô hình OpenConstruction Design, docs/23): công cụ đọc design_* chỉ có ở POST /api/v1/design/mcp
// (cùng khóa MCP; ERP phải bật OE_DESIGN_MCP_ENABLED=true, không thì 404). Đề xuất propose_design_* cũng gửi tới đó.
export const DESIGN_READ_TOOLS = new Set(['design_get_project', 'design_get_brief', 'design_list_revisions', 'design_get_job', 'design_get_revision_impact', 'design_get_estimate',
  'design_extract_brief_draft']);
export const DESIGN_PROPOSE_TOOLS = new Set(['propose_design_brief_values', 'propose_design_revision_decision', 'propose_design_estimate_rules', 'propose_design_generation']);
export const MCP_READ_TOOLS = new Set(['list_projects', 'get_project_summary', 'get_boq', 'get_schedule', 'get_risk_register', 'get_site_issues_summary', 'get_validation_results',
  'list_documents', 'list_project_rules', 'check_document_name', 'check_package_completeness', 'find_norm', 'search_cost_database',   // search_cost_database: cần bản vá 1 dòng ở ERP 20.9.0
  ...DESIGN_READ_TOOLS]);
export const MCP_PROPOSE_TOOLS = new Set(['propose_add_boq_position', 'propose_update_boq_position', 'propose_create_task', 'propose_create_rfi', 'propose_create_risk', 'propose_create_punch_item',
  'propose_shift_schedule_activity', 'propose_update_schedule_progress', ...DESIGN_PROPOSE_TOOLS]);
// Công cụ không nhận project_id (ERP lấy dự án từ revision_id; lược đồ cấm thuộc tính thừa): máy chủ không tự chèn project_id
export const READ_NO_PROJECT = new Set(['list_projects', 'design_get_revision_impact']);
export const PROPOSE_NO_PROJECT = new Set(['propose_design_revision_decision']);
// Công cụ Design đi đường /api/v1/design/mcp; còn lại /api/v1/mcp/
export const mcpPath = (name) => (DESIGN_READ_TOOLS.has(name) || DESIGN_PROPOSE_TOOLS.has(name) ? '/api/v1/design/mcp' : '/api/v1/mcp/');
export function assertMcpTool(name, kind) {
  const set = kind === 'propose' ? MCP_PROPOSE_TOOLS : MCP_READ_TOOLS;
  if (!set.has(name)) throw new ErpError(`Công cụ ERP "${name}" không được phép (${kind === 'propose' ? 'chỉ propose_* trong danh sách' : 'chỉ công cụ đọc'})`, 403);
  if (kind !== 'propose' && /^propose_/.test(name)) throw new ErpError('Công cụ đề xuất phải gọi qua eos_erp_propose', 403);
  if (TOOL_BLOCK.test(name)) throw new ErpError(`Công cụ ERP "${name}" bị chặn`, 403);
}

let rpcSeq = 0;
// Đọc phản hồi JSON hoặc SSE ("data: {...}") của máy chủ MCP
export function parseRpc(res) {
  if (res.json) return res.json;
  const lines = res.text.split(/\r?\n/).filter((l) => l.startsWith('data:')).map((l) => l.slice(5).trim());
  for (const l of lines.reverse()) { try { const j = JSON.parse(l); if (j.result || j.error) return j; } catch { /* bỏ qua */ } }
  throw new ErpError('ERP MCP trả phản hồi không đọc được', 502);
}
async function rpc(method, params, session, path = '/api/v1/mcp/') {
  const res = await http('POST', `${base()}${path}`, {
    'Content-Type': 'application/json', Authorization: `Bearer ${process.env.ERP_MCP_TOKEN}`, ...(session ? { 'Mcp-Session-Id': session } : {}),
  }, JSON.stringify({ jsonrpc: '2.0', id: ++rpcSeq, method, params }));
  if (res.status === 404 && path !== '/api/v1/mcp/') throw new ErpError('ERP chưa bật MCP của mô-đun Design (OE_DESIGN_MCP_ENABLED=true trong .env của ERP, docs/23)', 503);
  if (!res.ok) throw new ErpError(errMsg(res), res.status);
  return { body: method.startsWith('notifications/') ? null : parseRpc(res), session: res.headers.get('mcp-session-id') || session };
}

export async function mcpCall(name, args, kind = 'read') {
  if (!mcpConfigured()) throw new ErpError('Máy chủ MCP chưa cấu hình ERP_MCP_TOKEN (khóa MCP của ERP)', 503);
  assertMcpTool(name, kind);
  const path = mcpPath(name);
  const init = await rpc('initialize', { protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'eos-hive', version: '0.7.0' } }, undefined, path);
  if (init.body.error) throw new ErpError(`ERP MCP: ${init.body.error.message}`, 502);
  if (init.session) await rpc('notifications/initialized', {}, init.session, path).catch(() => {});
  const { body } = await rpc('tools/call', { name, arguments: args || {} }, init.session, path);
  if (body.error) throw new ErpError(`ERP MCP: ${String(body.error.message).slice(0, 200)}`, 502);
  const r = body.result || {};
  const texts = (r.content || []).filter((c) => c.type === 'text').map((c) => c.text);
  let data = r.structuredContent;
  if (data === undefined) { const t = texts.join('\n'); try { data = JSON.parse(t); } catch { data = t; } }
  if (r.isError) throw new ErpError(`ERP MCP ${name}: ${String(texts.join(' ') || 'lỗi').slice(0, 300)}`, 422);
  return trim(data);
}

// Mã đề xuất do ERP trả: structuredContent {action_id, status, title, project_id, confidence, fields}
export function proposalRef(data) {
  if (!data || typeof data !== 'object') return null;
  const v = data.action_id ?? data.proposal_id ?? data.id;
  return v !== undefined && /^[A-Za-z0-9_.:-]{1,80}$/.test(String(v)) ? String(v) : null;
}
