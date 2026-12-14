-- Bật kết nối OpenConstructionERP cho MỘT công ty và đặt quyền ERP của từng agent (chạy tay, idempotent):
--   psql -v company=<uuid công ty> -f deploy/setup_erp.sql
-- Sau đó cấp lại mã MCP cho agent đổi quyền (scripts/issue_agent_token.sh --revoke-old … <mã agent> …) để mã mang erp_read / erp_draft.
-- Hạ quyền (erp_access) có hiệu lực ngay, không cần thu hồi mã: CSDL kiểm lại ở mỗi lần gọi.
-- Quyền theo bảng phân vai (plan bước 1): draft = đọc + gửi đề xuất propose_* chờ người Apply; read = chỉ đọc. Agent chưa có (chưa tạo) thì bỏ qua.
\set ON_ERROR_STOP 1
UPDATE agent.company_settings SET erp_enabled = true WHERE company_id = :'company'::uuid;
UPDATE agent.agents g SET erp_access = v.acc
  FROM (VALUES ('ks-kinh-te-xd', 'draft'), ('du-toan', 'draft'), ('do-boc', 'draft'), ('dau-thau-mua-sam', 'draft'), ('ke-hoach-tien-do', 'draft'),
               ('chi-huy-ct', 'draft'), ('qaqc-hse', 'draft'),
               ('dieu-phoi', 'read'), ('ceo', 'read'), ('tai-chinh', 'read'), ('tham-tra-qc', 'read')) v(code, acc)
 WHERE g.code = v.code AND g.erp_access IS DISTINCT FROM v.acc
   AND EXISTS (SELECT 1 FROM agent.company_agents ca WHERE ca.agent_id = g.id AND ca.company_id = :'company'::uuid);
SELECT g.code, g.erp_access, g.active FROM agent.agents g JOIN agent.company_agents ca ON ca.agent_id = g.id AND ca.company_id = :'company'::uuid
 WHERE g.erp_access <> 'none' ORDER BY g.code;
