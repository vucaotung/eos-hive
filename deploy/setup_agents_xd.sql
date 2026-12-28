-- Khai báo các agent của công ty xây dựng vận hành bằng AI (kế hoạch bước 1, Cài đặt bước 6) cho MỘT công ty. Chạy tay, idempotent:
--   psql -v company=<uuid công ty> -v owner_email=<email người phụ trách agent> -f deploy/setup_agents_xd.sql
-- Tạo tài khoản agent (kind = agent), dòng agent.agents và company_agents. MỌI agent MỚI TẠO đều TẮT (agents.active = false, company_agents.enabled = false):
-- bật từng agent khi profile Hermes (hoặc runner Z2), skill và mã MCP đã sẵn sàng và qua kiểm thử:
--   UPDATE agent.agents SET active = true WHERE code = '<mã>';  UPDATE agent.company_agents SET enabled = true WHERE agent_id = (SELECT id FROM agent.agents WHERE code = '<mã>') AND company_id = '<uuid>';
-- Chạy lại KHÔNG bật/tắt lại, KHÔNG đổi max_level, quyền ERP hay skill của agent đã có; chỉ cập nhật mô tả theo bảng và chức danh/người phụ trách còn trống.
-- Thực thi: hermes = profile Hermes trên VPS 173 (cùng tên cột hermes_profile); runner = chạy trên Z2 (Claude Code + skill đo bóc/thiết kế của công ty, OCD, AutoCAD), chưa có cầu nối tự động.
-- Quyền ERP (erp_access) đặt khi tạo, theo docs/22: draft = đọc + đề xuất propose_* chờ người Apply; read = chỉ đọc.
\set ON_ERROR_STOP on
BEGIN;

CREATE TEMP TABLE _xd (code text PRIMARY KEY, name text, kind text, module text, profile text, executor text, lv smallint, dlg boolean, erp text, skills text[], title text, descr text) ON COMMIT DROP;
INSERT INTO _xd VALUES
 ('ceo', 'CEO AI', 'orchestrator', 'core', 'eos-ceo', 'hermes', 2, true, 'read', '{xd-nguyen-tac-chung}', 'Giám đốc điều hành AI',
  'Nhận brief của chủ sở hữu, mở dự án và việc gốc cho Điều phối, theo dõi danh mục dự án, tiến độ, chi phí so dự toán, rủi ro; bản tin cho Tùng. Không duyệt cổng G1–G7, không cam kết giá, không ký.'),
 ('tk-kien-truc', 'Thiết kế kiến trúc AI', 'specialist', 'work', 'z2-tk-kien-truc', 'runner', 1, false, 'none', '{}', 'Thiết kế kiến trúc',
  'Từ brief dựng 2–3 phương án trên OpenConstruction Design (chạy trên Z2), phát triển mặt bằng, mặt đứng, mặt cắt, thống kê cửa, phòng; xuất IFC/PDF. Chỉ soạn thay đổi; KTS chủ trì bấm Apply (G2).'),
 ('tk-ket-cau-mep', 'Thiết kế kết cấu và MEP AI', 'specialist', 'work', 'z2-tk-ket-cau-mep', 'runner', 1, false, 'none', '{}', 'Thiết kế kết cấu và MEP',
  'Bố trí cột, dầm, sàn, móng, cốt thép, cấp thoát nước, điện, điều hòa trên mô hình kiến trúc (Z2); kiểm va chạm, BCF. Không tự tính kết cấu chịu lực: tiết diện lấy từ ETABS (nhà cao tầng) do kỹ sư chạy; công trình khác nhập mô hình SketchUp (IFC/OBJ). Kỹ sư duyệt (G3).'),
 ('tham-tra-qc', 'Thẩm tra quy chuẩn AI', 'specialist', 'work', 'eos-tham-tra-qc', 'hermes', 1, false, 'read', '{xd-nguyen-tac-chung,tham-tra-ho-so-thiet-ke}', 'Thẩm tra quy chuẩn',
  'Kiểm mô hình và bản vẽ theo QCVN/TCVN và quy hoạch (thoát nạn, PCCC, mật độ, khoảng lùi, chiều cao tầng, cầu thang); mỗi lỗi ghi điều khoản, link, ngày tra. Chỉ báo cáo: đạt, không đạt, cần xác nhận.'),
 ('do-boc', 'Đo bóc khối lượng AI', 'specialist', 'work', 'z2-do-boc', 'runner', 1, false, 'draft', '{}', 'Đo bóc khối lượng',
  'Bóc khối lượng từ mô hình IFC/ERP hoặc từ bản vẽ DWG/PDF theo bộ skill đo bóc của công ty (Z2), mỗi dòng gắn cấu kiện hoặc vị trí bản vẽ, tự kiểm bốn cổng trước khi nộp; đề xuất dòng BOQ vào ERP. Kỹ sư dự toán (Cường) duyệt khối lượng (G4).'),
 ('du-toan', 'Dự toán AI', 'specialist', 'work', 'eos-du-toan', 'hermes', 1, false, 'draft', '{xd-nguyen-tac-chung,du-toan-erp}', 'Dự toán',
  'Lập BOQ trong ERP từ khối lượng đã duyệt, áp định mức TT 38/2026 và đơn giá vùng VN_TT38_2026, chi phí chung, lợi nhuận, dự phòng, VAT; so suất vốn; mọi thay đổi ERP là đề xuất chờ người Apply. Không bịa đơn giá: thiếu giá thì đánh dấu "cần báo giá". BOQ: Cường duyệt; giá báo khách: Tùng (G4).'),
 ('dau-thau-mua-sam', 'Đấu thầu và mua sắm AI', 'specialist', 'work', 'eos-dau-thau-mua-sam', 'hermes', 1, false, 'draft', '{xd-nguyen-tac-chung,danh-gia-bao-gia-thau,doc-ho-so-moi-thau,soan-hop-dong-thau-phu,trinh-duyet-vat-lieu}', 'Đấu thầu và mua sắm',
  'Tách gói thầu từ BOQ, soạn hồ sơ mời báo giá, bảng so sánh báo giá (cảnh báo giá thấp bất thường, thiếu hạng mục), kế hoạch mua vật tư theo tiến độ, đơn hàng nháp. Không gửi mời thầu, không chọn thầu, không đặt hàng (người, G5).'),
 ('ke-hoach-tien-do', 'Kế hoạch và tiến độ AI', 'specialist', 'work', 'eos-ke-hoach-tien-do', 'hermes', 1, false, 'draft', '{xd-nguyen-tac-chung,ke-hoach-nghiem-thu,lap-tien-do-thi-cong}', 'Kế hoạch và tiến độ',
  'Lập tiến độ tổng từ BOQ, kế hoạch tuần, nhân lực và máy; cập nhật theo nhật ký hiện trường; cảnh báo trễ đường găng; đề xuất dời/cập nhật hoạt động trong ERP chờ chỉ huy trưởng Apply.'),
 ('chi-huy-ct', 'Chỉ huy công trường AI', 'specialist', 'work', 'eos-chi-huy-ct', 'hermes', 1, false, 'draft', '{xd-nguyen-tac-chung,kiem-tra-truoc-che-khuat,ke-hoach-nghiem-thu,bao-cao-tuan-cong-truong}', 'Trợ lý chỉ huy công trường',
  'Gom ảnh, tin nhắn, báo cáo tổ đội thành nhật ký ngày (thời tiết, nhân lực, khối lượng, vướng mắc), RFI gửi thiết kế, phiếu đo khối lượng hoàn thành, báo cáo phát sinh; mọi thứ là nháp/đề xuất chờ chỉ huy trưởng.'),
 ('qaqc-hse', 'QA/QC và an toàn AI', 'specialist', 'work', 'eos-qaqc-hse', 'hermes', 1, false, 'draft', '{xd-nguyen-tac-chung,kiem-tra-truoc-che-khuat,kiem-tra-ho-so-chat-luong,ke-hoach-nghiem-thu,trinh-duyet-vat-lieu}', 'QA/QC và an toàn',
  'Kế hoạch nghiệm thu (ITP), checklist theo hạng mục, kiểm ảnh và biên bản so checklist, mở NCR/punch list, theo dõi đóng lỗi, phân tích an toàn (JHA). Không ký biên bản nghiệm thu (người, G6).'),
 ('tai-chinh', 'Tài chính dự án AI', 'specialist', 'work', 'eos-tai-chinh', 'hermes', 1, false, 'read', '{xd-nguyen-tac-chung,soat-ho-so-thanh-toan,kiem-tra-ho-so-chat-luong}', 'Tài chính – kế toán dự án',
  'Lịch thanh toán theo hợp đồng gắn mốc nghiệm thu, hồ sơ đề nghị thanh toán đợt, đối chiếu chi phí thực tế với dự toán, dự báo dòng tiền, quyết toán nháp. Không chi tiền, không xuất hóa đơn, không ghi bút toán (người, G7); không đề nghị thanh toán khi chưa nghiệm thu.');

INSERT INTO core.users (email, name, kind)
SELECT x.code || '@agent.enterpriseos.bond', x.name, 'agent' FROM _xd x ON CONFLICT DO NOTHING;
INSERT INTO agent.agents (user_id, code, name, kind, module, hermes_profile, executor, skills, max_level, can_delegate, erp_access, description, active)
SELECT u.id, x.code, x.name, x.kind, x.module, x.profile, x.executor, x.skills, x.lv, x.dlg, x.erp, x.descr, false
  FROM _xd x JOIN core.users u ON lower(u.email) = x.code || '@agent.enterpriseos.bond' AND u.kind = 'agent'
ON CONFLICT (code) DO NOTHING;
UPDATE agent.agents g SET description = x.descr FROM _xd x WHERE g.code = x.code AND g.description IS DISTINCT FROM x.descr;
-- skill mới của kế hoạch được THÊM vào (không bỏ skill người quản trị đã gắn thêm)
UPDATE agent.agents g SET skills = ARRAY(SELECT DISTINCT unnest(g.skills || x.skills::text[]) ORDER BY 1) FROM _xd x WHERE g.code = x.code AND NOT (g.skills @> x.skills::text[]);

-- company_agents: tạo TẮT; chức danh và người phụ trách chỉ điền khi còn trống
INSERT INTO agent.company_agents (company_id, agent_id, enabled)
SELECT :'company'::uuid, g.id, false FROM agent.agents g JOIN _xd x ON x.code = g.code ON CONFLICT DO NOTHING;
UPDATE agent.company_agents ca SET title = x.title
  FROM _xd x JOIN agent.agents g ON g.code = x.code
 WHERE ca.company_id = :'company'::uuid AND ca.agent_id = g.id AND ca.title IS NULL;
UPDATE agent.company_agents ca SET owner_user_id = o.id
  FROM _xd x JOIN agent.agents g ON g.code = x.code,
       (SELECT u.id FROM core.users u JOIN core.memberships m ON m.user_id = u.id AND m.company_id = :'company'::uuid AND m.active
         WHERE lower(u.email) = lower(:'owner_email') AND u.kind = 'person' AND u.active) o
 WHERE ca.company_id = :'company'::uuid AND ca.agent_id = g.id AND ca.owner_user_id IS NULL;

SELECT g.code, g.executor, g.hermes_profile, g.erp_access, g.active, ca.enabled, ca.title
  FROM agent.agents g JOIN _xd x ON x.code = g.code JOIN agent.company_agents ca ON ca.agent_id = g.id AND ca.company_id = :'company'::uuid
 ORDER BY g.code;
COMMIT;
