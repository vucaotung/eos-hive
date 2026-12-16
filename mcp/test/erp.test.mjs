// Máy khách ERP: danh sách cho phép, chặn ghi/xóa/thanh toán, chữ ký webhook. Thuần hàm, không cần mạng hay CSDL.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as erp from '../src/erp.mjs';
import { verify, header, normalize } from '../src/erpwebhook.mjs';

test('REST: chỉ GET, chỉ đường dẫn trong danh sách', () => {
  for (const p of ['/projects/', '/projects/42', '/boq/boqs/', '/boq/boqs/7f3c9a10-1b2c-4d5e-8f90-123456789abc', '/boq/boqs/12/structured/', '/costs/', '/procurement/', '/procurement/9', '/finance/', '/finance/15', '/schedule/schedules/3/activities/'])
    assert.ok(erp.assertReadable('GET', p), p);
  for (const m of ['POST', 'PUT', 'PATCH', 'DELETE']) assert.throws(() => erp.assertReadable(m, '/projects/'), /Chỉ được ĐỌC/);
  for (const p of ['/finance/payments/', '/finance/payments', '/finance/journal-entries/', '/projects/1/delete', '/procurement/12/approve', '/users/me/api-keys/', '/integrations/webhooks/',
    '/costs/actions/clear-region/VN_TT38_2026', '/costs/bulk/', '/projects/../users/', '/projects//', '/projects/1?x=1', '/boq/boqs/1/publish', '/rfq-bidding/3/award', '/mcp/tokens'])
    assert.throws(() => erp.assertReadable('GET', p), /không|bị chặn|hợp lệ/, p);
});
test('id phải có chữ số: không trùng đoạn tĩnh như "payments"', () => {
  assert.throws(() => erp.pathFor('invoice', 'payments'), /id hợp lệ/);
  assert.throws(() => erp.pathFor('project', '../1'), /id hợp lệ/);
  assert.throws(() => erp.pathFor('payments'), /không được phép/);
  assert.equal(erp.pathFor('invoice', 'inv-001'), '/finance/inv-001');
});
test('danh sách cho phép không chứa từ khóa nguy hiểm', () => {
  for (const r of erp.RESOURCES) assert.ok(!erp.BLOCK_WORDS.test(r.replace(/_/g, '-')) || r === 'tasks' || r === 'task', r);
  for (const t of erp.MCP_READ_TOOLS) assert.ok(!t.startsWith('propose_') && !erp.TOOL_BLOCK.test(t), t);
  for (const t of erp.MCP_PROPOSE_TOOLS) assert.ok(t.startsWith('propose_') && !erp.TOOL_BLOCK.test(t), t);
});
test('MCP: chỉ công cụ trong danh sách; propose_* không đi qua đường đọc', () => {
  assert.throws(() => erp.assertMcpTool('list_users', 'read'), /không được phép/);
  erp.assertMcpTool('search_cost_database', 'read');
  assert.throws(() => erp.assertMcpTool('propose_add_boq_position', 'read'), /không được phép/);
  assert.throws(() => erp.assertMcpTool('approve_proposal', 'propose'), /không được phép/);
  erp.assertMcpTool('get_site_issues_summary', 'read'); erp.assertMcpTool('propose_add_boq_position', 'propose');
});
test('tham số truy vấn: khóa lạ bị từ chối, limit có trần', () => {
  assert.throws(() => erp.cleanQuery({ 'a;b': 1 }), /không được phép/);
  assert.throws(() => erp.cleanQuery({ delete_all: 1 }), /không được phép/);
  assert.equal(erp.cleanQuery({ q: 'bê tông' }).get('limit'), '50');
  assert.equal(erp.cleanQuery({ limit: 100000 }).get('limit'), '200');
});
test('phản hồi MCP: JSON hoặc SSE; mã đề xuất action_id', () => {
  assert.deepEqual(erp.parseRpc({ json: { result: 1 }, text: '' }), { result: 1 });
  assert.deepEqual(erp.parseRpc({ json: null, text: 'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"a":2}}\n\n' }).result, { a: 2 });
  assert.equal(erp.proposalRef({ action_id: 'a1b2', status: 'pending' }), 'a1b2');
  assert.equal(erp.proposalRef({ action_id: 'x y' }), null);
});
test('webhook: chữ ký t=,v1= đúng định dạng ERP; sai/quá hạn/thiếu bí mật bị từ chối', () => {
  const sec = 'x'.repeat(32), raw = Buffer.from('{"event":"boq.updated"}'), ts = Math.floor(Date.now() / 1000);
  assert.equal(verify({ sec, sigHeader: header(sec, ts, raw), raw }), null);
  assert.equal(verify({ sec, sigHeader: `t=${ts},v1=${'0'.repeat(64)},v1=${header(sec, ts, raw).split('v1=')[1]}`, raw }), null, 'nhiều v1 (đổi bí mật)');
  assert.match(verify({ sec, sigHeader: header('y'.repeat(32), ts, raw), raw }), /không khớp/);
  assert.match(verify({ sec, sigHeader: header(sec, ts - 1000, raw), raw }), /quá hạn/);
  assert.match(verify({ sec: 'ngan', sigHeader: header(sec, ts, raw), raw }), /chưa cấu hình/);
  assert.match(verify({ sec, sigHeader: 'v1=abc', raw }), /sai X-OE-Signature/);
});
test('webhook: chuẩn hóa sự kiện ERP', () => {
  const a = normalize({ event: 'boq.position.created', event_id: 'e-000001', source_module: 'boq', data: { position_id: 'p9', boq_id: 'b7', ordinal: 3 } });
  assert.deepEqual([a.event_key, a.erp_kind, a.erp_id, a.erp_project_id], ['e-000001', 'boq', 'b7', null]);
  const b = normalize({ event: 'procurement.po.created', data: { po_id: 'po-12', project_id: 'prj-1' } }, 'dlv-000009');
  assert.deepEqual([b.event_key, b.erp_kind, b.erp_id, b.erp_project_id], ['dlv-000009', 'po', 'po-12', 'prj-1']);
});
test('đọc dự án, BOQ, tiến độ, tài liệu qua công cụ đọc của MCP ERP', () => {
  assert.deepEqual(erp.mcpRouteFor('projects'), ['list_projects', {}]);
  assert.deepEqual(erp.mcpRouteFor('boq_structured', 'b-12', { project_id: 'p-1' }), ['get_boq', { project_id: 'p-1', boq_id: 'b-12', limit: 500 }]);
  assert.deepEqual(erp.mcpRouteFor('documents', undefined, { project_id: 'p-1', q: 'hợp đồng' }), ['list_documents', { project_id: 'p-1', query: 'hợp đồng', limit: 200 }]);
  assert.throws(() => erp.mcpRouteFor('boqs', undefined, {}), /project_id/);
  assert.throws(() => erp.mcpRouteFor('boq', '../x', { project_id: 'p-1' }), /id hợp lệ/);
  assert.equal(erp.mcpRouteFor('invoices', undefined, {}), null, 'tài chính không có công cụ MCP: vẫn REST');
  for (const [t] of Object.values(erp.MCP_READ_ROUTES).map((f) => f('x1', { project_id: 'p1' }))) assert.ok(erp.MCP_READ_TOOLS.has(t), t);
});
test('Design (OCD): công cụ design_* đi /api/v1/design/mcp; tên propose_design_* đúng tên ERP 20.9', () => {
  for (const t of ['design_list_revisions', 'design_get_revision_impact', 'design_get_estimate']) { erp.assertMcpTool(t, 'read'); assert.equal(erp.mcpPath(t), '/api/v1/design/mcp'); }
  for (const t of ['propose_design_revision_decision', 'propose_design_estimate_rules', 'propose_design_generation', 'propose_design_brief_values']) { erp.assertMcpTool(t, 'propose'); assert.equal(erp.mcpPath(t), '/api/v1/design/mcp'); }
  for (const t of ['propose_revision_decision', 'propose_estimate_rules', 'propose_generation']) assert.throws(() => erp.assertMcpTool(t, 'propose'), /không được phép/, t);
  assert.throws(() => erp.assertMcpTool('propose_design_revision_decision', 'read'), /không được phép/);
  assert.equal(erp.mcpPath('get_boq'), '/api/v1/mcp/');
  assert.ok(erp.READ_NO_PROJECT.has('design_get_revision_impact') && erp.PROPOSE_NO_PROJECT.has('propose_design_revision_decision'));
});
