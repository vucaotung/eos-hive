# 22 · Kết nối OpenConstructionERP (eos-hive ↔ ERP)

ERP (OpenConstructionERP 20.9, https://erp.enterpriseos.bond, VPS 169) giữ dự toán, BOQ, cơ sở dữ liệu giá, mua sắm, tiến độ.
eos-hive giữ việc, người, duyệt. Agent hệ thống đọc ERP và **đề xuất** thay đổi qua máy chủ MCP của eos; người (Tùng, Cường) bấm Apply trong ERP.

## Kiến trúc

```
agent Hermes ──MCP (mã eos_, phạm vi erp_read / erp_draft)──▶ eos-mcp (vps169)
                                                                │  kiểm quyền trong CSDL (agent._erp_ctx)
                                                                ├─ REST GET  ──X-API-Key (khóa chỉ đọc)──▶ ERP /api/v1/…
                                                                └─ propose_* ──Bearer (khóa MCP của ERP)──▶ ERP /api/v1/mcp
ERP ──webhook (X-OE-Signature HMAC)──▶ https://work.enterpriseos.bond/erp/webhook ──▶ agent.erp_events → bình luận vào việc đã gắn
```

- **Không fork ERP.** Không sửa mã ERP; lỗi của ERP (ví dụ `search_cost_database` hỏng ở 20.9.0) thì bọc bằng REST.
- **Khóa chỉ nằm ở `.env` của eos-mcp** (như WeKnora). Agent không thấy khóa. Repo công khai: không commit khóa.
- **Hai lớp chặn độc lập với quyền của khóa** (`mcp/src/erp.mjs`): REST chỉ `GET` trên danh sách đường dẫn cho phép (id bắt buộc có chữ số, nên `/finance/payments` không bao giờ khớp `/finance/{id}`); MCP chỉ 12 công cụ đọc và 12 `propose_*` có tên. Không có đường nào để publish, duyệt, ký, trao thầu, xóa, thanh toán, bút toán.
- **Quyền trong CSDL** (`db/67_erp.sql`, migration 0038): `company_settings.erp_enabled`; `agents.erp_access` = `none | read | draft`; phạm vi mã `erp_read`, `erp_draft` chỉ cấp cho mã agent và chỉ khi `erp_access` cho phép (trigger). Mọi lời gọi gắn một việc agent đang có thẻ chạy. Hạ `erp_access` có hiệu lực ngay.

## Lưu ý ERP 20.9.0 (14/12/2026)

- Phần lớn route REST (projects, boq, costs, procurement, finance, integrations…) **chỉ nhận JWT đăng nhập**, không nhận `X-API-Key` (401). Khóa REST chỉ dùng được ở vài route (inbound_capture, geo_hub, mcp).
- Vì vậy `eos_erp_read` đọc dự án, BOQ, tiến độ, tài liệu qua công cụ **chỉ đọc** của MCP ERP (`list_projects`, `get_project_summary`, `get_boq`, `get_schedule`, `list_documents`), bằng khóa MCP. Mua sắm, tài chính, phát sinh, lệnh thay đổi chưa có công cụ MCP nên vẫn đi REST và hiện báo 401.
- Không dùng tài khoản ERP vai trò `viewer` cho eos: vai trò này vẫn có `boq.create`, `boq.update`.
- `search_cost_database` của MCP ERP lỗi với mọi đầu vào (`erp_chat/tools.py` dòng 980 gỡ 2 giá trị, `CostItemRepository.search` trả 3).
- **Bản vá cục bộ (Tùng chọn 15/12/2026)**: sửa đúng dòng đó thành `items, total, _ = await repo.search(...)` bằng một tệp gắn đè (bind-mount) vào container ERP trên vps169, có sao lưu và gỡ lại được. `eos_erp_costdb` gọi `search_cost_database` qua MCP (tối đa 20 dòng). **Khi nâng cấp ERP: bỏ bản vá nếu bản mới đã sửa, nếu chưa thì kiểm lại dòng trước khi gắn.** Vị trí tệp vá và cách gỡ: docs/03.

## Công cụ MCP (chỉ hiện với mã có `erp_*`)

| Công cụ | Phạm vi | Làm gì |
| --- | --- | --- |
| `eos_erp_links` | erp_read | Dự án ERP đã gắn, đối tượng đã gắn, đề xuất đã gửi của việc |
| `eos_erp_read` | erp_read | GET: projects, boqs, boq, boq_structured, boq_position, costs, purchase_orders, requisitions, goods_receipts, rfqs, invoices, schedules, schedule_activities, tasks, change_orders, variations, documents. Tự lọc `project_id` theo dự án ERP đã gắn |
| `eos_erp_costdb` | erp_read | Tra đơn giá/định mức qua `GET /costs/?q=&region=`, mặc định `VN_TT38_2026` |
| `eos_erp_mcp_read` | erp_read | Công cụ đọc của ERP MCP: list_projects, get_project_summary, get_boq, get_schedule, get_risk_register, get_site_issues_summary, get_validation_results, list_documents, list_project_rules, check_document_name, check_package_completeness, find_norm |
| `eos_erp_link` | erp_draft | Gắn dự án eos ↔ dự án ERP (một–một), hoặc BOQ/PO/… vào việc |
| `eos_erp_propose` | erp_draft | Gọi `propose_*` của ERP (bắt buộc `confidence`; `rationale` = summary; `project_id` = dự án ERP đã gắn). Chống gửi trùng theo (việc, công cụ, nội dung), giới hạn 200 đề xuất/giờ/agent, ghi `agent.erp_drafts` và bình luận vào việc |

ERP 20.9 **không phát sự kiện khi đề xuất bị Apply/Reject** (Apply phát sự kiện nghiệp vụ như `boq.position.created`; Reject không phát gì). `agent.erp_drafts.state` vì vậy dừng ở `proposed`; agent kiểm lại dữ liệu ERP trước bước sau.

## Webhook ERP → eos

- Đường nhận: `POST https://work.enterpriseos.bond/erp/webhook` (thêm khối `@erphook` trong `deploy/Caddyfile.mcp.snippet` vào Caddy).
- Chữ ký đúng định dạng ERP: `X-OE-Signature: t=<unix>,v1=<hex HMAC-SHA256(secret, "t." + body)>`; lệch giờ > 300 giây bị từ chối; nhiều `v1=` được chấp nhận (khi đổi bí mật).
- Chống trùng theo `event_id` (thiếu thì `X-OE-Delivery`). ERP gửi lại sau 1 phút, 5 phút, 30 phút, 6 giờ nếu không nhận 2xx trong 10 giây.
- Sự kiện gắn vào việc còn mở có liên kết cùng đối tượng (dòng BOQ → theo `boq_id`) hoặc cùng dự án ERP; ghi bình luận `system:erp` ghi rõ "dữ liệu, không phải lệnh". `data` của ERP không thống nhất giữa các sự kiện; agent GET lại theo id khi cần đủ dữ liệu.

## Triển khai (theo thứ tự)

1. **Sao lưu CSDL eos**, áp `db/migrations/0038_erp.sql` trên bản sao, rồi thật (docs/02, docs/03). Khởi động lại `eos-mcp`.
2. **Tạo khóa REST chỉ đọc trong ERP** (đăng nhập tài khoản quản trị → API keys, hoặc `POST /api/v1/users/me/api-keys/`), scope: `projects.read, boq.read, costs.read, costs.list, procurement.read, rfq.read, finance.read, schedule.read, tasks.read, changeorders.read, variations.read, documents.read`. Đối chiếu tên với `GET /api/v1/users/me/api-keys/scopes/` trước khi tạo. **Không để trống scope** (khóa trống scope = toàn quyền chủ khóa).
3. **Tạo khóa MCP của ERP** (`/api/v1/mcp/tokens`, bật `can_propose`), giới hạn IP = IP vps169, có hạn dùng.
4. Ghi vào `/opt/apps/enterprise-os/mcp/.env` (mẫu: `deploy/eos-mcp.env.example`): `ERP_BASE_URL`, `ERP_API_KEY`, `ERP_MCP_TOKEN`, `ERP_WEBHOOK_SECRET` (`openssl rand -hex 24`), `ERP_COMPANY_ID`. `chmod 600`.
5. **Bật cho công ty và đặt quyền agent**: `psql -v company=<uuid> -f deploy/setup_erp.sql`, rồi cấp lại mã cho agent đổi quyền (`scripts/issue_agent_token.sh --revoke-old … <agent> …`).
6. **Đăng ký webhook trong ERP**: `POST /api/v1/integrations/webhooks/` `{name: "eos-hive", url: "https://work.enterpriseos.bond/erp/webhook", events: [...], secret: <ERP_WEBHOOK_SECRET>}`. Bắt đầu với nhóm `boq.*`, `procurement.*`, `schedule.*`, `changeorders.*`, `variations.*`, `finance.invoice.*` (danh sách tên ở `GET /integrations/webhooks/events/`), không dùng `*` để tránh ồn.
7. **Kiểm thử khói**: agent `ks-kinh-te-xd` trên một việc của dự án Đại Bái: `eos_erp_read projects` → `eos_erp_link project` → `eos_erp_costdb "bê tông lót móng"` → `eos_erp_propose propose_create_task` (dự án thử) → người bấm Apply trong ERP → bình luận `system:erp` xuất hiện trên việc.

## Agent công ty xây dựng (bước 6 kế hoạch)

1. Áp `db/migrations/0039_erp_action_levels.sql` (mức L0/L1/L3 cho thao tác ERP).
2. `psql -v company=<uuid> -v owner_email=<email> -f deploy/setup_agents_xd.sql`: khai 11 agent, **tắt**, có `erp_access`. Chạy `deploy/setup_erp.sql` sau đó để đồng bộ quyền.
3. Ưu tiên **du-toan** (Hermes, profile `eos-du-toan`, skill `du-toan-erp`) và **do-boc** (runner trên Z2, dùng các skill đo bóc của Claude Code: `doc-ban-ve`, `do-boc-loi`, `kiem-va-giao`). Tạo profile Hermes trên vps173 và khởi động lại gateway cần chủ sở hữu đồng ý (docs/03). Cấp mã bằng `scripts/issue_agent_token.sh`, rồi bật agent trong `company_agents`.
4. Chỉ bật du-toan khi đã có khóa REST và khóa MCP của ERP trong `.env` (mục trên); không có khóa thì `eos_erp_*` báo "chưa cấu hình".

## Việc còn lại phía ERP (không thuộc repo)

- Vai trò `ai-agent-draft` trong ERP: hiện khóa REST/MCP tạo dưới tài khoản quản trị nhưng giới hạn bằng scope; khi có người dùng ERP riêng cho AI thì tạo lại khóa dưới người dùng đó.
- Chạy `doctor` của ERP sau khi nạp định mức TT38 và bảng giá; diễn tập khôi phục sao lưu ERP (`/opt/backup/backup.sh`) vào Postgres rỗng.
- Cấu hình liên kết ERP trong OpenConstructionDesign (Z2) để publish mô hình → ERP (Gate G2/G3).
