-- 0039 · Mức tự chủ (agent.action_levels) cho hành động ERP: erp.read L0, erp.propose L1; phát hành dự toán, gửi mời thầu, trao thầu, đặt hàng, ký nghiệm thu, thanh toán = L3 (chỉ người).
-- Nguồn chính: db/67_erp.sql (cuối tệp). Idempotent (ON CONFLICT DO NOTHING). Áp sau 0038.
-- down: DELETE FROM agent.action_levels WHERE action LIKE 'erp.%' (chỉ khi chưa có agent.confirmations tham chiếu).
BEGIN;
SET search_path = agent, work, core, public;

-- ---------- Mức tự chủ cho hành động ERP (migration 0039): agent chỉ đọc và đề xuất; mọi cam kết tiền, hợp đồng, nghiệm thu là L3 (chỉ người, cổng G4–G7) ----------
INSERT INTO agent.action_levels (action, level, name, note) VALUES
 ('erp.read',             0, 'Đọc dữ liệu ERP (dự án, BOQ, giá, mua sắm, tiến độ)', 'eos_erp_read, eos_erp_costdb, eos_erp_mcp_read'),
 ('erp.propose',          1, 'Gửi đề xuất propose_* vào ERP', 'chỉ có hiệu lực khi người bấm Apply trong ERP'),
 ('erp.estimate.publish', 3, 'Phát hành, khóa dự toán; chốt giá báo khách', 'chỉ người (G4: BOQ Cường, giá Tùng)'),
 ('erp.tender.send',      3, 'Gửi hồ sơ mời thầu, mời báo giá ra ngoài', 'chỉ người (G5)'),
 ('erp.tender.award',     3, 'Chọn thầu, trao thầu, ký hợp đồng', 'chỉ người (G5)'),
 ('erp.po.place',         3, 'Xác nhận đơn đặt hàng với nhà cung cấp', 'chỉ người (G5)'),
 ('erp.acceptance.sign',  3, 'Ký biên bản nghiệm thu', 'chỉ người có chứng chỉ (G6)'),
 ('erp.payment.record',   3, 'Chi tiền, ghi nhận thanh toán, xuất hóa đơn, bút toán', 'chỉ người (G7); không thanh toán trước nghiệm thu')
ON CONFLICT (action) DO NOTHING;
COMMIT;
