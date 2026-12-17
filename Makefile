# Dùng: make help
.DEFAULT_GOAL := help
help: ## Liệt kê lệnh
	@grep -E '^[a-z_-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'
test-db: ## Dựng CSDL thử, chạy test lược đồ + agent (cần EOS_TEST_DSN)
	scripts/test_db.sh
test-mcp: ## Kiểm thử đầu–cuối máy chủ MCP (sau test-db)
	scripts/test_mcp.sh
ui: ## Dựng giao diện React (web/ui → web/public); phải commit kết quả
	cd web/ui && ([ -d node_modules ] || npm ci --ignore-scripts --no-audit --no-fund) && npm run build
test-migration: ## Migration 0030 và 0.6 (0031…) áp hai lần trên CSDL trước 0030 và khớp lược đồ mới (cần quyền CREATE DATABASE)
	scripts/check_migration_30.sh
	scripts/check_migrations_v06.sh
test-web: ## Kiểm thử đầu–cuối máy chủ web + API (Google giả lập)
	scripts/test_web.sh
test-bridge: ## Kiểm thử cầu nối với Hermes giả lập (cần postgrest)
	scripts/test_bridge.sh
test-runner: ## Kiểm thử runner Z2 (MCP giả, lệnh ngoài giả)
	scripts/test_runner.sh
test-pipeline: ## Kiểm thử pipeline hồ sơ (Python; cần pip install -r pipeline/requirements.txt)
	PYTHONUTF8=1 python3 -m unittest discover -s pipeline/test
test-cad2ifc: ## Kiểm thử cad2ifc (DXF → IFC → đo bóc; cần pip install -r cad2ifc/requirements.txt)
	PYTHONUTF8=1 python3 -m unittest discover -s cad2ifc/test -t .
test-skills: ## Kiểm định dạng skill Hermes (frontmatter, công cụ thật, không đóng cứng số hiệu pháp luật)
	python3 -I scripts/check_skills.py
test: test-db test-migration test-mcp test-web test-bridge test-runner test-pipeline test-cad2ifc test-skills ## Chạy toàn bộ
acceptance: ## Nghiệm thu đầu–cuối trên MÁY THẬT (tốn LLM; ONLY=A1,A3 để chọn kịch bản)
	scripts/acceptance.sh $(if $(ONLY),--only $(ONLY))
audit: ## Kiểm toán bảo mật trên MÁY THẬT (chỉ đọc; checklist docs/06)
	scripts/security_audit.sh
restore-drill: ## Diễn tập khôi phục sao lưu vào Postgres rỗng trên Z2 (FRESH=1 để sao lưu mới trước)
	scripts/restore_drill.sh $(if $(FRESH),--fresh)
secrets: ## Quét bí mật trước khi commit
	scripts/check_secrets.sh
schema: ## Ghép db/*.sql thành eos-schema.sql
	scripts/build_schema.sh > eos-schema.sql
hooks: ## Cài hook pre-commit quét bí mật
	scripts/install_hooks.sh
